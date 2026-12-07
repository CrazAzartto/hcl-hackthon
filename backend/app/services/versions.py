"""Version resolver + conflict detector (FR-04). Owner: Sunny.

S0 STUB — passes passages through unchanged. Real implementation lands in S6 (ARCHITECTURE §7.2 steps 3–4).
"""
from sqlalchemy.orm import Session

from app.errors import Forbidden, NotFound
from app.models import Document, User
from app.services.access import can_view
from app.types import Passage, Section, VersionNote


def resolve(passages: list[Passage]) -> tuple[list[Passage], list[VersionNote]]:
    return passages, []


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
