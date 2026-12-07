"""Clause comparison (FR-05). Owner: Nisarg (Member 4 – Version Management & Compliance).

S0 STUB — returns an empty comparison. Keep the signature exactly (ARCHITECTURE §4.1).
"""
from sqlalchemy.orm import Session

from app.errors import NotFound
from app.models import Document, User
from app.services.versions import get_sections
from app.types import CompareResult


def compare(db: Session, user: User, doc_a: int, doc_b: int, topic: str | None) -> CompareResult:
    docs = []
    for doc_id in (doc_a, doc_b):
        get_sections(db, doc_id, user)  # access check (raises Forbidden / NotFound)
        doc = db.get(Document, doc_id)
        if doc is None:
            raise NotFound("document")
        docs.append({"id": doc.id, "title": doc.title, "version": doc.version})
    return CompareResult(doc_a=docs[0], doc_b=docs[1], rows=[], summary="Comparison not implemented yet.", summary_mode="rule")
