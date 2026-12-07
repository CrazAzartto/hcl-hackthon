"""Audit log (FR-08, ARCHITECTURE §5, §7.5). Owner: Nisarg (Member 4 – Version Management & Compliance).

log_query(db, user, question, passages, result, kind="ask", latency_ms=None) -> query_id

What one call records (one transaction, rolled back on any error):
  queries         who (user_id), when (created_at), what (kind + question), the outcome
                  (answer text / comparison summary, status, mode, abstain reason, confidence),
                  version + conflict notes (they carry the document ids), latency and model.
  query_passages  every source passage as a chunk id + rank + score, and whether it was cited.
                  The chunk id leads to the exact chunk text and document version -> replayable.
  citations       marker, chunk id, a quote of at most 200 characters, valid flag.

Privacy: passage TEXT is never stored, only chunk ids. Quotes are short and come from passages
the user was allowed to see (access filtering happens before retrieval / comparison). The
query history endpoints re-check visibility for whoever reads the log later.

Kinds: "ask" (AnswerResult), "compare" (CompareResult, logged through compare.audit_record),
"search" (retrieval only: no answer, just the passages).
"""
from collections.abc import Mapping, Sequence

from sqlalchemy.orm import Session

from app.models import Citation, Query, QueryPassage, User

QUERY_KINDS = ("ask", "compare", "search")
QUOTE_MAX = 200
MARKER_MAX = 8
# queries.answer_mode vocabulary is llm | extractive | abstained (§5). A rule-based comparison
# summary is built from the documents' own text, so it is stored as "extractive".
_COMPARE_MODES = {"llm": "llm", "rule": "extractive"}


def log_query(
    db: Session,
    user: User,
    question: str,
    passages: Sequence[Mapping],
    result: Mapping,
    kind: str = "ask",
    latency_ms: int | None = None,
) -> int:
    """Store one ask / compare / search and return its query id."""
    if kind not in QUERY_KINDS:
        raise ValueError(f"unknown query kind {kind!r}; expected one of {QUERY_KINDS}")
    if user is None or user.id is None:
        raise ValueError("an audit record needs a persisted user")

    citations = [c for c in result.get("citations") or [] if c.get("chunk_id") is not None]
    cited = {c["chunk_id"] for c in citations if c.get("valid", True)}
    try:
        query = Query(
            user_id=user.id,
            kind=kind,
            question=question,
            latency_ms=latency_ms,
            model=result.get("model"),
            version_notes=[dict(n) for n in result.get("version_notes") or []],
            **_outcome(kind, result),
        )
        db.add(query)
        db.flush()  # gives query.id
        _add_passages(db, query.id, passages, cited)
        _add_citations(db, query.id, citations)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return query.id


def _outcome(kind: str, result: Mapping) -> dict:
    """The queries columns that describe the outcome, per kind."""
    if kind == "ask":
        return {
            "answer_text": result.get("answer"),
            "answer_mode": result.get("answer_mode"),
            "status": result.get("status"),
            "abstain_reason": result.get("abstain_reason"),
            "confidence": result.get("confidence"),
        }
    if kind == "compare":
        return {
            "answer_text": result.get("summary"),
            "answer_mode": _COMPARE_MODES.get(result.get("summary_mode") or "", None),
            "status": "answered",
            "abstain_reason": None,
            "confidence": None,
        }
    return {"answer_text": None, "answer_mode": None, "status": None, "abstain_reason": None, "confidence": None}


def _add_passages(db: Session, query_id: int, passages: Sequence[Mapping], cited: set[int]) -> None:
    seen: set[int] = set()
    for position, p in enumerate(passages, start=1):
        chunk_id = p.get("chunk_id")
        if chunk_id is None or chunk_id in seen:
            continue
        seen.add(chunk_id)
        db.add(QueryPassage(
            query_id=query_id,
            chunk_id=chunk_id,
            rank=int(p.get("rank") or position),
            score_rrf=float(p.get("score_rrf") or 0.0),
            used_in_answer=chunk_id in cited,
        ))


def _add_citations(db: Session, query_id: int, citations: list[Mapping]) -> None:
    for c in citations:
        db.add(Citation(
            query_id=query_id,
            chunk_id=c["chunk_id"],
            marker=str(c.get("marker") or "")[:MARKER_MAX],
            quote=(c.get("quote") or "")[:QUOTE_MAX],
            valid=bool(c.get("valid", True)),
        ))
