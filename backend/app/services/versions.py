"""Version resolver (FR-04, ARCHITECTURE §7.2 step 3) + section access for comparison. Owner: Nisarg (Member 4 – Version Management & Compliance).

Conflict detection (§7.2 step 4) lives in services/conflicts.py; resolve() appends its
``conflict`` notes after the version notes.

How a family's *current* version is chosen
------------------------------------------
Passages are grouped by ``family``. Within a family, a document is *eligible* to be
current only if its status is ``approved`` AND it has a valid ``effective_date`` that
is on or before today. The eligible document with the latest effective date is the
current one (ties: higher version number, then higher doc id, so the result never
depends on input order). Drafts, superseded, unknown-status and future-dated
documents are never promoted.

What happens to the other passages of a family
-----------------------------------------------
Family HAS a current version among the passages:
  * superseded, or approved but older      -> dropped, note ``newer_version_exists``
  * approved, effective date in the future -> dropped, note ``not_yet_effective``
  * draft                                  -> dropped (not approved text)
  * unknown status, or approved w/o version or date -> kept, note ``unknown_version``
    (it can't be ordered against the current one, so it is flagged, not hidden)
Family has NO current version among the passages (nothing better to fall back on):
  * superseded                             -> kept, note ``superseded_used``
  * approved, effective date in the future -> kept, note ``not_yet_effective``
  * unknown status, or approved w/o version or date -> kept, note ``unknown_version``
  * draft                                  -> kept (never promoted to current)

Kept passages are returned unchanged (same dicts, same ``rank`` values), ordered by
``rank``. Notes are ordered by the best rank of the passages they describe.

``drop_superseded=False`` (``/search`` with ``include_superseded``): nothing is dropped —
the passages listed as "dropped" above are kept — but the same notes are produced, so the
caller still sees which version is current. Conflicts are still only checked between
each family's current version.

Status values
-------------
Raw status strings are mapped by ``normalise_status`` (case- and space-insensitive):
``approved`` / ``current`` (Nexora dataset) -> approved, ``superseded`` -> superseded,
``draft`` -> draft, ``unknown`` -> unknown. Anything else (or empty) -> unknown, which
is flagged with an ``unknown_version`` note and never treated as current.
"""
import re
from datetime import date

from sqlalchemy.orm import Session

from app.errors import Forbidden, NotFound
from app.models import Document, User
from app.services import conflicts
from app.services.access import can_view
from app.types import NoteKind, Passage, Section, VersionNote

# Raw status (lower-cased, trimmed) -> canonical status (ARCHITECTURE §5).
# "current" is the Nexora dataset's word for the approved, in-force version (DESIGN.md §14).
_STATUS_ALIASES = {
    "approved": "approved",
    "current": "approved",
    "draft": "draft",
    "superseded": "superseded",
    "unknown": "unknown",
}


def normalise_status(raw: str | None) -> str:
    """Map a raw status string to approved | draft | superseded | unknown.

    Unrecognised or empty values become "unknown" — never "approved".
    """
    return _STATUS_ALIASES.get((raw or "").strip().lower(), "unknown")


def resolve(passages: list[Passage], drop_superseded: bool = True) -> tuple[list[Passage], list[VersionNote]]:
    """Prefer each family's current approved version and explain what was set aside.

    ``drop_superseded=False`` keeps outdated passages (still flagged) — used by /search
    when the caller asks for superseded versions too.
    """
    return _resolve_at(passages, date.today(), drop_superseded=drop_superseded)


# ---------------------------------------------------------------- internals
def _resolve_at(
    passages: list[Passage],
    today: date,
    similarity: conflicts.SimilarityFn | None = None,
    drop_superseded: bool = True,
) -> tuple[list[Passage], list[VersionNote]]:
    """resolve() with an explicit "today" (and optional similarity function) for tests."""
    ordered = sorted(passages, key=lambda p: (p["rank"], p["chunk_id"]))

    families: dict[str, list[Passage]] = {}
    for p in ordered:
        families.setdefault(_family_key(p), []).append(p)

    kept_ids: set[int] = set()
    current_doc_ids: set[int] = set()
    notes: list[tuple[int, int, VersionNote]] = []  # (best rank, tie-break, note)
    for family_passages in families.values():
        kept, family_notes, current_id = _resolve_family(family_passages, today, drop_superseded)
        kept_ids.update(p["chunk_id"] for p in kept)
        notes.extend(family_notes)
        if current_id is not None:
            current_doc_ids.add(current_id)

    kept = [p for p in ordered if p["chunk_id"] in kept_ids]
    notes.sort(key=lambda item: (item[0], item[1]))
    # Conflict detection (§7.2 step 4) only looks at each family's current version.
    current = [p for p in kept if p["doc_id"] in current_doc_ids]
    conflict_notes = conflicts.detect_conflicts(current, similarity=similarity)
    return kept, [note for _, _, note in notes] + conflict_notes


def _resolve_family(
    passages: list[Passage], today: date, drop: bool = True
) -> tuple[list[Passage], list[tuple[int, int, VersionNote]], int | None]:
    """(kept passages, notes, current doc id) for one family."""
    docs: dict[int, list[Passage]] = {}
    for p in passages:  # already in rank order
        docs.setdefault(p["doc_id"], []).append(p)

    eligible = [doc_id for doc_id, ps in docs.items() if _is_eligible(ps[0], today)]
    current_id = max(eligible, key=lambda d: _currency_key(docs[d][0])) if eligible else None
    current = docs[current_id][0] if current_id is not None else None

    kept: list[Passage] = []
    notes: list[tuple[int, int, VersionNote]] = []
    for doc_id, ps in docs.items():
        doc = ps[0]
        status = _status(doc)
        eff = _parse_date(doc.get("effective_date"))
        sort_key = (ps[0]["rank"], doc_id)

        def note(kind: NoteKind, message: str, doc_ids: list[int]) -> None:
            notes.append((*sort_key, VersionNote(kind=kind, message=message, doc_ids=doc_ids,
                                                 chunk_ids=[p["chunk_id"] for p in ps])))

        if doc_id == current_id:
            kept.extend(ps)
        elif _is_unknown(doc):
            kept.extend(ps)
            note("unknown_version", _unknown_message(doc), [doc_id])
        elif status == "approved" and eff is not None and eff > today:
            if current is not None:
                if not drop:
                    kept.extend(ps)
                note("not_yet_effective",
                     f"{_label(doc)} takes effect on {eff.isoformat()} and is not in force yet; "
                     f"{_label(current)} (effective {current['effective_date']}) applies until then.",
                     [doc_id, current_id])
            else:
                kept.extend(ps)
                note("not_yet_effective",
                     f"{_label(doc)} takes effect on {eff.isoformat()} and is not in force yet.", [doc_id])
        elif current is not None:
            # superseded, older approved, or draft: the current version wins.
            if not drop:
                kept.extend(ps)
            if status != "draft":
                note("newer_version_exists",
                     f"{_label(doc)} ({_describe_status(doc)}) also matches; "
                     f"{_label(current)} (effective {current['effective_date']}) is the current version and was used.",
                     [doc_id, current_id])
        else:
            kept.extend(ps)
            if status == "superseded":
                note("superseded_used",
                     f"{_label(doc)} is superseded and no current approved version of "
                     f"{doc['family'] or doc['doc_title']} was retrieved; this text may be outdated.",
                     [doc_id])
    return kept, notes, current_id


def _family_key(p: Passage) -> str:
    family = (p.get("family") or "").strip().casefold()
    return family or f"doc:{p['doc_id']}"


def _status(p: Passage) -> str:
    return normalise_status(p.get("status"))


def _parse_date(value: object) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            return None
    return None


def _has_version(p: Passage) -> bool:
    return bool((p.get("version") or "").strip())


def _is_eligible(p: Passage, today: date) -> bool:
    eff = _parse_date(p.get("effective_date"))
    return _status(p) == "approved" and _has_version(p) and eff is not None and eff <= today


def _is_unknown(p: Passage) -> bool:
    """Status unknown/unrecognised, or an approved doc missing its version or effective date.

    An explicit ``superseded`` or ``draft`` status is trusted even when dates are missing.
    """
    status = _status(p)
    if status == "unknown":
        return True
    return status == "approved" and (not _has_version(p) or _parse_date(p.get("effective_date")) is None)


def _version_tuple(version: str | None) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version or ""))


def _currency_key(p: Passage) -> tuple:
    return (_parse_date(p["effective_date"]), _version_tuple(p.get("version")), p["doc_id"])


def _label(p: Passage) -> str:
    version = (p.get("version") or "").strip()
    return f"{p['doc_title']} v{version}" if version else f"{p['doc_title']} (no version)"


def _describe_status(doc: Passage) -> str:
    if _status(doc) == "superseded":
        return "superseded"
    return f"older approved version, effective {doc['effective_date']}"


def _unknown_message(p: Passage) -> str:
    missing = []
    if not _has_version(p):
        missing.append("version")
    if _parse_date(p.get("effective_date")) is None:
        missing.append("effective date")
    raw_status = (p.get("status") or "").strip()
    unrecognised = _status(p) == "unknown" and raw_status.lower() not in ("", "unknown")
    if _status(p) == "unknown" and not unrecognised:
        missing.append("approval status")
    parts = []
    if missing:
        parts.append(f"{' and '.join(missing)} not found")
    if unrecognised:
        parts.append(f"status {raw_status!r} is not recognised")
    what = "; ".join(parts) if parts else "version information not found"
    return f"{_label(p)}: {what} — answers from this document will be flagged."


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
