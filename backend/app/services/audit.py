"""Audit log of questions, passages, answers and citations (FR-08, ARCHITECTURE §7.5). Owner: Nisarg (Member 4 – Version Management & Compliance).

One call writes three tables in one transaction:
  queries         — question, answer, mode, status, reason, confidence, version notes, latency, model
  query_passages  — chunk id + rank + RRF score of every retrieved passage, and whether it was cited
  citations       — marker, chunk id, short quote (≤ 200 chars), valid flag
Passages are stored as chunk IDS only, never their text: a reviewer replays a query by following the
chunk id to the exact chunk + document version. Only passages the asker was allowed to see ever
reach this function (access filtering happens before retrieval), so nothing restricted leaks here.
"""
from sqlalchemy.orm import Session

from app.models import Citation, Query, QueryPassage, User
from app.types import AnswerResult, Passage

QUOTE_MAX = 200
_COMPARE_MODE = {"llm": "llm", "rule": "extractive"}  # compare's summary_mode → queries.answer_mode


def _answer_fields(result: dict) -> dict:
    """Map an AnswerResult (ask) or CompareResult (compare) onto the queries columns."""
    if "summary" in result and "answer" not in result:  # compare
        return {"answer_text": result.get("summary"), "answer_mode": _COMPARE_MODE.get(result.get("summary_mode")),
                "status": "answered", "abstain_reason": None, "confidence": None}
    return {"answer_text": result.get("answer"), "answer_mode": result.get("answer_mode"),
            "status": result.get("status"), "abstain_reason": result.get("abstain_reason"),
            "confidence": result.get("confidence")}


def log_query(
    db: Session,
    user: User,
    question: str,
    passages: list[Passage],
    result: AnswerResult | dict,
    kind: str = "ask",
    latency_ms: int | None = None,
) -> int:
    """Persist one ask/compare and return its query_id. `latency_ms` is optional (added kwarg)."""
    query = Query(
        user_id=user.id, kind=kind, question=question, latency_ms=latency_ms, model=result.get("model"),
        version_notes=[dict(n) for n in result.get("version_notes", [])], **_answer_fields(result),
    )
    db.add(query)
    db.flush()  # assigns query.id

    cites = result.get("citations", [])
    cited_ids = {c["chunk_id"] for c in cites if c.get("valid", True)}
    for p in passages:
        db.add(QueryPassage(query_id=query.id, chunk_id=p["chunk_id"], rank=p["rank"],
                            score_rrf=p["score_rrf"], used_in_answer=p["chunk_id"] in cited_ids))
    for c in cites:
        db.add(Citation(query_id=query.id, chunk_id=c["chunk_id"], marker=c["marker"],
                        quote=(c.get("quote") or "")[:QUOTE_MAX], valid=bool(c.get("valid", True))))
    db.commit()
    return query.id
