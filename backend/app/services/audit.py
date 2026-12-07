"""Audit log of questions, passages, answers and citations (FR-08). Owner: Nisarg (Member 4 – Version Management & Compliance).

S0 STUB — no-op returning 0. Keep the signature exactly (ARCHITECTURE §4.1).
Rule: store chunk ids only, never copy restricted passage text.
"""
from sqlalchemy.orm import Session

from app.models import User
from app.types import AnswerResult, Passage


def log_query(
    db: Session,
    user: User,
    question: str,
    passages: list[Passage],
    result: AnswerResult | dict,
    kind: str = "ask",
) -> int:
    return 0
