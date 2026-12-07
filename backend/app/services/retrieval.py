"""Hybrid retrieval (BM25 + MiniLM cosine, fused with RRF). Owner: Sunny.

S0 STUB — returns no passages. Real implementation lands in S3 (ARCHITECTURE §7.2).
"""
from sqlalchemy.orm import Session

from app.models import User
from app.types import Passage


def search(
    db: Session,
    query: str,
    user: User,
    k: int = 8,
    doc_ids: list[int] | None = None,
    include_superseded: bool = False,
) -> list[Passage]:
    return []


def count_restricted_matches(db: Session, query: str, user: User) -> int:
    """Number of restricted chunks relevant to the query that this user can't see (count only)."""
    return 0
