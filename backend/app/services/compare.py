"""Clause comparison (FR-05, ARCHITECTURE §7.4). Owner: Nisarg (Member 4 – Version Management & Compliance).

compare(db, user, doc_a, doc_b, topic) -> CompareResult   (signature frozen, §4.1)

1. Access first: both documents go through versions.get_sections(), which raises
   NotFound (404) or Forbidden (403) before any text is read. Same id twice -> 422.
2. Clauses: one per section. Chunk texts are re-read by id and joined with the chunker's
   overlap removed (the last sentences of a chunk are repeated at the start of the next),
   so long sections don't produce fake "duplicated text" differences.
3. Alignment, in order (each section is used at most once):
     a. same section number AND same heading
     b. same heading (unique on both sides)          — renumbered sections
     c. same section number, wording similarity ≥ 0.3 — renamed headings
     d. content similarity ≥ 0.6 (MiniLM cosine when available, else difflib word ratio)
   Left over: only in A -> "removed", only in B -> "added".
4. Each pair: word-level difflib diff + similarity ratio. "same" when nothing changed, or
   when the ratio is > 0.98 and no changed word contains a digit (cosmetic edits only —
   a "30" -> "15" change is never hidden). Otherwise "modified".
5. Topic (optional): keep rows that contain one of the top passages for the topic in
   either document (retrieval.search restricted to that document, superseded included).
6. Rule summary: what is compared (version vs cross-document, statuses), counts, and the
   most important changes with [A#]/[B#] markers, where # is the 1-based row number and
   A/B point to that row's chunk_a/chunk_b.

Superseded and future versions are never dropped here: comparing old and new is the point.
No LLM is used; summary_mode is "rule".
"""
import difflib
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

import numpy as np
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Chunk, Document, User
from app.services import embeddings, retrieval
from app.services.sections import PREAMBLE
from app.services.versions import get_sections, normalise_status
from app.types import CompareResult, Section

SAME_RATIO = 0.98
ALIGN_MIN_SIMILARITY = 0.6
NUMBER_MATCH_MIN_SIMILARITY = 0.3
TOPIC_K_PER_DOC = 3
SUMMARY_MAX_CHANGES = 3
FRAGMENT_MAX = 60
OVERLAP_MIN_CHARS = 20
OVERLAP_MAX_CHARS = 600

_TOKEN_RE = re.compile(r"\S+\s*")
_HEADING_NUMBER_RE = re.compile(r"^\s*(?:section\s+)?\d+(?:\.\d+)*[.)]?\s*", re.IGNORECASE)


@dataclass
class Clause:
    index: int
    label: str
    number: str | None
    heading: str
    text: str
    chunk_ids: list[int]
    chunk_starts: list[int]  # character offset in `text` where each chunk's own content starts
    tokens: list[str] = field(default_factory=list)

    def chunk_at(self, char_pos: int) -> int | None:
        """Chunk id that holds the character at char_pos."""
        if not self.chunk_ids:
            return None
        chosen = self.chunk_ids[0]
        for cid, start in zip(self.chunk_ids, self.chunk_starts):
            if start <= char_pos:
                chosen = cid
        return chosen


@dataclass
class Row:
    a: Clause | None
    b: Clause | None
    similarity: float
    change: str
    diff: list[dict]
    chunk_a: int | None
    chunk_b: int | None


# ---------------------------------------------------------------- public API
def compare(db: Session, user: User, doc_a: int, doc_b: int, topic: str | None) -> CompareResult:
    if doc_a == doc_b:
        raise ApiError(422, "VALIDATION_ERROR", "doc_a_id and doc_b_id must be two different documents",
                       [{"field": "doc_b_id"}])
    sections_a = get_sections(db, doc_a, user)  # access check: raises NotFound / Forbidden
    sections_b = get_sections(db, doc_b, user)
    document_a, document_b = db.get(Document, doc_a), db.get(Document, doc_b)

    clauses_a = _clauses(db, sections_a)
    clauses_b = _clauses(db, sections_b)
    rows = _rows(clauses_a, clauses_b)

    topic = (topic or "").strip() or None
    if topic:
        hits = _topic_chunk_ids(db, user, topic, [doc_a, doc_b])
        rows = [r for r in rows if _row_chunk_ids(r) & hits]

    return CompareResult(
        doc_a=_doc_ref(document_a),
        doc_b=_doc_ref(document_b),
        rows=[_row_out(r) for r in rows],
        summary=_summary(document_a, document_b, rows, topic, date.today()),
        summary_mode="rule",
    )


def audit_record(result: CompareResult) -> tuple[list[dict], dict]:
    """(passages, result) to hand to audit.log_query(kind="compare").

    Only chunk ids and short changed fragments are logged — never whole clause texts.
    """
    passages: list[dict] = []
    citations: list[dict] = []
    seen: set[int] = set()
    for i, row in enumerate(result["rows"], start=1):
        for side in ("a", "b"):
            chunk_id = row[f"chunk_{side}"]
            if chunk_id is None:
                continue
            citations.append({"marker": f"{side.upper()}{i}", "chunk_id": chunk_id,
                              "quote": _fragment(row["diff"], "delete" if side == "a" else "insert"),
                              "valid": True})
            if chunk_id not in seen:
                seen.add(chunk_id)
                passages.append({"chunk_id": chunk_id, "rank": len(passages) + 1,
                                 "score_rrf": float(row["similarity"])})
    return passages, {"summary": result["summary"], "summary_mode": result["summary_mode"],
                      "citations": citations, "version_notes": []}


# ---------------------------------------------------------------- clauses
def _clauses(db: Session, sections: list[Section]) -> list[Clause]:
    ids = [cid for s in sections for cid in s["chunk_ids"]]
    texts = {c.id: c.text for c in db.query(Chunk).filter(Chunk.id.in_(ids))} if ids else {}
    clauses = []
    for i, s in enumerate(sections):
        text, starts = merge_chunk_texts([texts.get(cid, "") for cid in s["chunk_ids"]])
        clause = Clause(index=i, label=s["section"], number=s["section_number"], heading=_heading(s["section"]),
                        text=text, chunk_ids=list(s["chunk_ids"]), chunk_starts=starts)
        clause.tokens = _TOKEN_RE.findall(text)
        clauses.append(clause)
    return clauses


def merge_chunk_texts(texts: list[str]) -> tuple[str, list[int]]:
    """Join chunk texts, dropping the overlap the chunker repeats at the start of a chunk.

    Returns (text, start offset of each chunk's new content). Whitespace is normalised.
    """
    merged, starts = "", []
    for raw in texts:
        text = " ".join(raw.split())
        if not merged:
            starts.append(0)
            merged = text
            continue
        rest = text[_overlap_length(merged, text):].lstrip()
        starts.append(len(merged) + 1 if rest else len(merged))
        if rest:
            merged = f"{merged} {rest}"
    return merged, starts


def _overlap_length(previous: str, following: str) -> int:
    """Longest prefix of `following` (on a word boundary, ≥ 20 chars) that ends `previous`."""
    longest = min(len(previous), len(following), OVERLAP_MAX_CHARS)
    for k in range(longest, OVERLAP_MIN_CHARS - 1, -1):
        if not previous.endswith(following[:k]):
            continue
        at_word_end = k == len(following) or following[k] == " "
        at_word_start = k == len(previous) or previous[-k - 1] == " "
        if at_word_end and at_word_start:
            return k
    return 0


def _heading(label: str) -> str:
    words = re.findall(r"[a-z0-9]+", _HEADING_NUMBER_RE.sub("", label).lower())
    return " ".join(words)


def _keys(tokens: list[str]) -> list[str]:
    return [t.strip() for t in tokens]


def word_similarity(a: Clause, b: Clause) -> float:
    if not a.tokens and not b.tokens:
        return 1.0
    return difflib.SequenceMatcher(None, _keys(a.tokens), _keys(b.tokens), autojunk=False).ratio()


# ---------------------------------------------------------------- alignment
def _rows(clauses_a: list[Clause], clauses_b: list[Clause]) -> list[Row]:
    pairs: dict[int, int] = {}  # a.index -> b.index
    free_a = {c.index: c for c in clauses_a}
    free_b = {c.index: c for c in clauses_b}

    def pair(a: Clause, b: Clause) -> None:
        pairs[a.index] = b.index
        free_a.pop(a.index)
        free_b.pop(b.index)

    # a. same number and heading
    for a in clauses_a:
        match = next((b for b in free_b.values() if a.number and b.number == a.number and b.heading == a.heading), None)
        if match is not None:
            pair(a, match)
    # b. same heading, unique on both sides
    heading_count_a = Counter(c.heading for c in free_a.values())
    heading_count_b = Counter(c.heading for c in free_b.values())
    for a in list(free_a.values()):
        if a.heading and heading_count_a[a.heading] == 1 and heading_count_b[a.heading] == 1:
            pair(a, next(b for b in free_b.values() if b.heading == a.heading))
    # c. same number, heading renamed, wording still related
    for a in list(free_a.values()):
        match = next((b for b in free_b.values() if a.number and b.number == a.number), None)
        if match is not None and word_similarity(a, match) >= NUMBER_MATCH_MIN_SIMILARITY:
            pair(a, match)
    # d. content similarity, best pairs first
    if free_a and free_b:
        sims = _content_similarity(list(free_a.values()), list(free_b.values()))
        candidates = sorted(((s, ai, bi) for (ai, bi), s in sims.items() if s >= ALIGN_MIN_SIMILARITY),
                            key=lambda t: (-t[0], t[1], t[2]))
        for _, ai, bi in candidates:
            if ai in free_a and bi in free_b:
                pair(free_a[ai], free_b[bi])

    by_a = {c.index: c for c in clauses_a}
    keyed: list[tuple[tuple, Row]] = []
    for b in clauses_b:
        a_index = next((ai for ai, bi in pairs.items() if bi == b.index), None)
        row = _pair_row(by_a[a_index], b) if a_index is not None else _single_row(None, b)
        keyed.append(((b.index, 0, 0), row))
    for a in clauses_a:
        if a.index in pairs:
            continue
        previous = [pairs[i] for i in range(a.index) if i in pairs]
        keyed.append(((max(previous) if previous else -1, 1, a.index), _single_row(a, None)))
    return [row for _, row in sorted(keyed, key=lambda kv: kv[0])]


def _content_similarity(free_a: list[Clause], free_b: list[Clause]) -> dict[tuple[int, int], float]:
    """Cosine of MiniLM vectors when the model is loaded; otherwise difflib word ratio.

    A zero vector (model failed for that text) is never read as "similar": that pair
    falls back to the word ratio.
    """
    unit_a: list[np.ndarray | None] = [None] * len(free_a)
    unit_b: list[np.ndarray | None] = [None] * len(free_b)
    if embeddings.available():
        vecs = np.asarray(embeddings.encode([c.text for c in free_a + free_b]), dtype=np.float32)
        units = [v / n if n > 1e-6 else None for v, n in zip(vecs, np.linalg.norm(vecs, axis=1))]
        unit_a, unit_b = units[: len(free_a)], units[len(free_a):]
    out: dict[tuple[int, int], float] = {}
    for a, va in zip(free_a, unit_a):
        for b, vb in zip(free_b, unit_b):
            out[(a.index, b.index)] = float(va @ vb) if va is not None and vb is not None else word_similarity(a, b)
    return out


# ---------------------------------------------------------------- rows + diff
def _pair_row(a: Clause, b: Clause) -> Row:
    matcher = difflib.SequenceMatcher(None, _keys(a.tokens), _keys(b.tokens), autojunk=False)
    ratio = matcher.ratio() if (a.tokens or b.tokens) else 1.0
    ops: list[dict] = []
    first_a = first_b = None
    changed: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            _add(ops, "equal", "".join(b.tokens[j1:j2]))
            continue
        if first_a is None:
            first_a, first_b = _char_pos(a.tokens, i1), _char_pos(b.tokens, j1)
        if tag in ("delete", "replace"):
            _add(ops, "delete", "".join(a.tokens[i1:i2]))
            changed += a.tokens[i1:i2]
        if tag in ("insert", "replace"):
            _add(ops, "insert", "".join(b.tokens[j1:j2]))
            changed += b.tokens[j1:j2]
    cosmetic = ratio > SAME_RATIO and not any(ch.isdigit() for tok in changed for ch in tok)
    change = "same" if not changed or cosmetic else "modified"
    return Row(a=a, b=b, similarity=round(ratio, 3), change=change, diff=ops,
               chunk_a=a.chunk_at(first_a or 0), chunk_b=b.chunk_at(first_b or 0))


def _single_row(a: Clause | None, b: Clause | None) -> Row:
    if a is not None:
        return Row(a=a, b=None, similarity=0.0, change="removed",
                   diff=[{"op": "delete", "text": a.text}] if a.text else [], chunk_a=a.chunk_at(0), chunk_b=None)
    return Row(a=None, b=b, similarity=0.0, change="added",
               diff=[{"op": "insert", "text": b.text}] if b.text else [], chunk_a=None, chunk_b=b.chunk_at(0))


def _add(ops: list[dict], op: str, text: str) -> None:
    if not text:
        return
    if ops and ops[-1]["op"] == op:
        ops[-1]["text"] += text
    else:
        ops.append({"op": op, "text": text})


def _char_pos(tokens: list[str], index: int) -> int:
    return sum(len(t) for t in tokens[:index])


def _row_chunk_ids(row: Row) -> set[int]:
    return set(row.a.chunk_ids if row.a else []) | set(row.b.chunk_ids if row.b else [])


def _row_out(row: Row) -> dict:
    return {
        "section_a": row.a.label if row.a else None,
        "section_b": row.b.label if row.b else None,
        "similarity": row.similarity,
        "change": row.change,
        "text_a": row.a.text if row.a else None,
        "text_b": row.b.text if row.b else None,
        "diff": row.diff,
        "chunk_a": row.chunk_a,
        "chunk_b": row.chunk_b,
    }


# ---------------------------------------------------------------- topic
def _topic_chunk_ids(db: Session, user: User, topic: str, doc_ids: list[int]) -> set[int]:
    """Top passages for the topic inside each document (access-filtered, superseded included)."""
    hits: set[int] = set()
    for doc_id in doc_ids:
        for p in retrieval.search(db, topic, user, k=TOPIC_K_PER_DOC, doc_ids=[doc_id], include_superseded=True):
            hits.add(p["chunk_id"])
    return hits


# ---------------------------------------------------------------- summary
def _doc_ref(doc: Document) -> dict:
    return {"id": doc.id, "title": doc.title, "version": doc.version}


def _doc_label(doc: Document) -> str:
    version = f"v{doc.version}" if doc.version else "(no version)"
    effective = f", effective {doc.effective_date.isoformat()}" if doc.effective_date else ""
    return f"{doc.title} {version}{effective}"


def _status_flag(name: str, doc: Document, today: date) -> str | None:
    status = normalise_status(doc.status)
    if status == "superseded":
        return f"{name} is a superseded version"
    if status == "draft":
        return f"{name} is a draft"
    if status == "unknown" or not doc.version or doc.effective_date is None:
        return f"{name} has an unknown version or effective date"
    if doc.effective_date > today:
        return f"{name} is not in force until {doc.effective_date.isoformat()}"
    return None


def _framing(doc_a: Document, doc_b: Document, today: date) -> str:
    same_family = (doc_a.family or "").strip().casefold() == (doc_b.family or "").strip().casefold()
    kind = f"Version comparison ({doc_a.family})" if same_family else "Cross-document comparison (different policy families)"
    text = f"{kind}: A = {_doc_label(doc_a)}; B = {_doc_label(doc_b)}."
    if same_family and doc_a.effective_date and doc_b.effective_date and doc_a.effective_date > doc_b.effective_date:
        text += " A is the newer version, so 'added' means text found only in the older B."
    flags = [f for f in (_status_flag("A", doc_a, today), _status_flag("B", doc_b, today)) if f]
    if flags:
        text += " Note: " + "; ".join(flags) + "."
    return text


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= FRAGMENT_MAX else text[: FRAGMENT_MAX - 1].rstrip() + "…"


def _fragment(diff: list[dict], op: str) -> str:
    """First changed fragment of the given op ('delete' = A side, 'insert' = B side), ≤ 60 chars."""
    return next((_short(d["text"]) for d in diff if d["op"] == op), "")


def _has_digit(text: str) -> bool:
    return any(ch.isdigit() for ch in text)


def _change_pairs(diff: list[dict]) -> list[tuple[str, str]]:
    """(old, new) for each run of delete/insert ops between two equal ops."""
    pairs, old, new = [], "", ""
    for op in diff + [{"op": "equal", "text": ""}]:
        if op["op"] == "equal":
            if old or new:
                pairs.append((old, new))
            old = new = ""
        elif op["op"] == "delete":
            old += op["text"]
        else:
            new += op["text"]
    return pairs


def _change_line(i: int, row: Row) -> str:
    if row.change == "added":
        return f"{row.b.label} added [B{i}]"
    if row.change == "removed":
        return f"{row.a.label} removed [A{i}]"
    pairs = _change_pairs(row.diff)
    old, new = next((p for p in pairs if _has_digit(p[0] + p[1])), pairs[0] if pairs else ("", ""))
    old, new = _short(old), _short(new)
    detail = f"'{old}' → '{new}'" if old and new else (f"removed '{old}'" if old else f"added '{new}'")
    return f"{row.b.label} modified: {detail} [A{i}][B{i}]"


def _summary_priority(item: tuple[int, Row]) -> tuple:
    """Number changes in real clauses first, then other changes; the document header last."""
    i, row = item
    is_header = (row.b or row.a).label == PREAMBLE
    numeric = any(_has_digit(d["text"]) for d in row.diff if d["op"] != "equal") and row.change == "modified"
    return (is_header, not numeric, i)


def _summary(doc_a: Document, doc_b: Document, rows: list[Row], topic: str | None, today: date) -> str:
    parts = [_framing(doc_a, doc_b, today)]
    if not rows:
        parts.append(f'No section of either document matches the topic "{topic}".' if topic
                     else "Neither document has any sections to compare.")
        return " ".join(parts)
    counts = Counter(r.change for r in rows)
    scope = f' on "{topic}"' if topic else ""
    parts.append(f"{len(rows)} section(s) compared{scope}: {counts['modified']} modified, {counts['added']} added, "
                 f"{counts['removed']} removed, {counts['same']} unchanged.")
    changes = sorted(((i, r) for i, r in enumerate(rows, start=1) if r.change != "same"), key=_summary_priority)
    shown = [_change_line(i, r) for i, r in changes[:SUMMARY_MAX_CHANGES]]
    if shown:
        parts.append("; ".join(shown) + ".")
    if len(changes) > SUMMARY_MAX_CHANGES:
        parts.append(f"{len(changes) - SUMMARY_MAX_CHANGES} more change(s) in the table.")
    if not changes:
        parts.append("No substantive differences found.")
    return " ".join(parts)
