"""Version resolver + conflict detector (FR-04, ARCHITECTURE §7.2 steps 3–4). Owner: Nisarg (Member 4 – Version Management & Compliance).

resolve(passages) does three things, in order:
  1. Version choice per policy family: a passage from a superseded or not-yet-effective version is
     dropped when a current version of the same family is also in the results ("v1.0 also matches;
     v2.0 used"). If no current version matched, the passage is kept and flagged instead.
  2. Flags: unknown version/date → "unknown_version"; future effective date → "not_yet_effective".
  3. Conflicts: two DIFFERENT current documents among the top passages that talk about the same thing
     but state different values for the same unit (INR, days, hours, %) → "conflict" note, both cited.
     "The same thing" = similar text (cosine, or word overlap without embeddings) AND section headings
     that share a word ("Meal Limits" / "Meals and Allowances"); "Submission Process" vs "Applying for
     Leave" both mention working days but are different rules.
It never invents anything: every note names the documents/sections it came from.
"""
import re
from datetime import date

import numpy as np
from sqlalchemy.orm import Session

from app.errors import Forbidden, NotFound
from app.models import Document, User
from app.services import embeddings
from app.services.abstain import content_words
from app.services.access import can_view
from app.services.bm25_index import tokenize
from app.types import Passage, Section, VersionNote

CONFLICT_TOP_N = 5
RELEVANT_TOP_N = 5  # passages (by fused score) strong enough to raise version notes...
RELEVANT_MIN_COSINE = 0.4  # ...and actually similar: cosine >= 0.4 or BM25 >= half the best BM25
CONFLICT_MIN_COSINE = 0.6
CONFLICT_MIN_WORD_OVERLAP = 0.2  # fallback when embeddings are unavailable

# "INR 2,000", "USD 60", "15 days", "30 minutes", "10%"
_MONEY = re.compile(r"\b(INR|USD|EUR|Rs\.?)\s?(\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)
_QUANTITY = re.compile(
    r"\b(\d[\d,]*(?:\.\d+)?)\s*(%|percent|working days|business days|days|hours|minutes|weeks|months|years)\b",
    re.IGNORECASE,
)


def _label(p: Passage) -> str:
    return f"{p['doc_title']} v{p['version']}" if p["version"] else f"{p['doc_title']} (no version)"


def _is_future(p: Passage, today: date) -> bool:
    return bool(p["effective_date"]) and date.fromisoformat(p["effective_date"]) > today


def _is_current(p: Passage, today: date) -> bool:
    return p["status"] in ("approved", "unknown") and not _is_future(p, today)


def _note(kind: str, message: str, passages: list[Passage]) -> VersionNote:
    return VersionNote(
        kind=kind, message=message,
        doc_ids=sorted({p["doc_id"] for p in passages}), chunk_ids=[p["chunk_id"] for p in passages],
    )


def _resolve_versions(passages: list[Passage], drop: bool, today: date) -> tuple[list[Passage], list[VersionNote]]:
    current_by_family: dict[str, Passage] = {}
    for p in passages:
        if _is_current(p, today) and p["status"] != "unknown":
            current_by_family.setdefault(p["family"], p)
    # Only strong matches (top N by fused score) produce notes; weak outdated matches are dropped silently.
    by_score = sorted(passages, key=lambda p: -p["score_rrf"])
    best_bm25 = max((p["score_bm25"] for p in passages), default=0.0)
    relevant = {
        p["chunk_id"] for p in by_score[:RELEVANT_TOP_N]
        if p["score_vec"] >= RELEVANT_MIN_COSINE or (best_bm25 > 0 and p["score_bm25"] >= 0.5 * best_bm25)
    }

    kept: list[Passage] = []
    notes: list[VersionNote] = []
    seen_note: set[tuple[str, int]] = set()
    for p in passages:
        key = (p["family"], p["doc_id"])
        current = current_by_family.get(p["family"])
        outdated = p["status"] == "superseded" or _is_future(p, today)
        if outdated and drop and p["chunk_id"] not in relevant:
            continue
        if p["chunk_id"] not in relevant:
            seen_note.add(key)  # keep the passage, but a weak match doesn't raise a flag
            kept.append(p)
            continue
        if p["status"] == "superseded":
            if current is not None and drop:
                if key not in seen_note:
                    notes.append(_note("newer_version_exists",
                                       f"{_label(p)} (superseded) also matches; {_label(current)} "
                                       f"(effective {current['effective_date']}) is used.", [p, current]))
                    seen_note.add(key)
                continue
            if key not in seen_note:
                notes.append(_note("superseded_used",
                                   f"{_label(p)} is superseded — this text may be out of date; check the current version.", [p]))
        elif _is_future(p, today):
            if current is not None and drop:
                if key not in seen_note:
                    notes.append(_note("not_yet_effective",
                                       f"{_label(p)} takes effect on {p['effective_date']}; the current rule is "
                                       f"{_label(current)}.", [p, current]))
                    seen_note.add(key)
                continue
            if key not in seen_note:
                notes.append(_note("not_yet_effective",
                                   f"{_label(p)} is not effective until {p['effective_date']}.", [p]))
        elif p["status"] == "unknown" and key not in seen_note:
            notes.append(_note("unknown_version",
                               f"{p['doc_title']} has no version or effective date — confirm it is current.", [p]))
        seen_note.add(key)
        kept.append(p)
    return kept, notes


def _values(text: str) -> dict[str, list[tuple[str, set[str]]]]:
    """unit → [(normalised value, context words around it)]."""
    found: dict[str, list[tuple[str, set[str]]]] = {}

    def context(start: int, end: int) -> set[str]:
        window = text[max(0, start - 40): end + 40]
        return {t for t in tokenize(window) if not t[0].isdigit()}

    for m in _MONEY.finditer(text):
        unit = m.group(1).upper().rstrip(".").replace("RS", "INR")
        found.setdefault(unit, []).append((m.group(2).replace(",", ""), context(m.start(), m.end())))
    for m in _QUANTITY.finditer(text):
        unit = m.group(2).lower().replace("percent", "%").replace("business days", "working days")
        found.setdefault(unit, []).append((m.group(1).replace(",", ""), context(m.start(), m.end())))
    return found


def _fmt(unit: str, value: str) -> str:
    """'INR', '2000' → 'INR 2,000'; 'days', '15' → '15 days'."""
    shown = f"{int(value):,}" if value.isdigit() else value
    return f"{unit} {shown}" if unit.isupper() else f"{shown} {unit}".replace(" %", "%")


def _similar(a: Passage, b: Passage, vectors: dict[int, np.ndarray] | None) -> bool:
    if vectors is not None:
        return float(vectors[a["chunk_id"]] @ vectors[b["chunk_id"]]) >= CONFLICT_MIN_COSINE
    wa, wb = set(tokenize(a["text"])), set(tokenize(b["text"]))
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= CONFLICT_MIN_WORD_OVERLAP


def _same_topic_headings(a: Passage, b: Passage) -> bool:
    """Section headings share a content word (numbering ignored, plurals folded)."""
    def words(p: Passage) -> set[str]:
        return set(content_words(re.sub(r"^[\d.\s]+", "", p["section"] or "")))
    return bool(words(a) & words(b))


def _first_conflict(a: Passage, b: Passage) -> str | None:
    va, vb = _values(a["text"]), _values(b["text"])
    for unit in va.keys() & vb.keys():
        for value_a, ctx_a in va[unit]:
            for value_b, ctx_b in vb[unit]:
                # same unit, different value, and the numbers describe the same thing (shared context word)
                if value_a != value_b and ctx_a & ctx_b:
                    return f"{_fmt(unit, value_a)} vs {_fmt(unit, value_b)}"
    return None


def detect_conflicts(passages: list[Passage]) -> list[VersionNote]:
    top = passages[:CONFLICT_TOP_N]
    vectors = None
    if embeddings.available():
        encoded = embeddings.encode([p["text"] for p in top])
        vectors = {p["chunk_id"]: v for p, v in zip(top, encoded)}
    notes: list[VersionNote] = []
    seen_pairs: set[frozenset[int]] = set()
    for i, a in enumerate(top):
        for b in top[i + 1:]:
            pair = frozenset((a["doc_id"], b["doc_id"]))
            if a["family"] == b["family"] or pair in seen_pairs:
                continue
            if not _similar(a, b, vectors) or not _same_topic_headings(a, b):
                continue
            values = _first_conflict(a, b)
            if values:
                seen_pairs.add(pair)
                notes.append(_note("conflict",
                                   f"{_label(a)} §{a['section']} and {_label(b)} §{b['section']} state different "
                                   f"values for the same rule ({values}) — both are cited; check with the policy owner.",
                                   [a, b]))
    return notes


def resolve(passages: list[Passage], drop_superseded: bool = True) -> tuple[list[Passage], list[VersionNote]]:
    """Prefer current approved versions, flag version issues and conflicts. Ranks are renumbered."""
    today = date.today()
    kept, notes = _resolve_versions(passages, drop_superseded, today)
    current_only = [p for p in kept if _is_current(p, today)]
    notes += detect_conflicts(current_only)
    for rank, p in enumerate(kept, start=1):
        p["rank"] = rank
    return kept, notes


def get_sections(db: Session, doc_id: int, user: User) -> list[Section]:
    """All sections of a document, in order, for clause comparison. Raises Forbidden / NotFound."""
    doc = db.get(Document, doc_id)
    if doc is None:
        raise NotFound("document")
    if not can_view(user, doc.visibility):
        raise Forbidden()
    sections: list[Section] = []
    for chunk in doc.chunks:
        if sections and sections[-1]["section"] == chunk.section:
            last = sections[-1]
            last["text"] += "\n" + chunk.text
            last["page_end"] = chunk.page_end
            last["chunk_ids"].append(chunk.id)
        else:
            sections.append(
                Section(
                    section=chunk.section,
                    section_number=chunk.section_number,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    text=chunk.text,
                    chunk_ids=[chunk.id],
                )
            )
    return sections
