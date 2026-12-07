"""POST /api/ask (§6.10). Owner: Sunny (Member 3 – RAG & AI Question Answering).

Flow: retrieval.search (access-filtered) + count_restricted_matches → versions.resolve → qa.answer
→ audit.log_query → response. The LLM never causes an error here: qa falls back to extractive.
"""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import check_llm_rate, get_current_user
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.schemas import AskRequest, AskResponse
from app.services import audit, qa, retrieval, versions

router = APIRouter(tags=["ask"])


def _passage_brief(p: dict) -> dict:
    return {"chunk_id": p["chunk_id"], "rank": p["rank"], "doc_id": p["doc_id"], "doc_title": p["doc_title"],
            "version": p["version"], "section": p["section"], "page_start": p["page_start"],
            "score_rrf": p["score_rrf"]}


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    started = time.perf_counter()
    question = body.question.strip()
    if not question:
        raise ApiError(422, "VALIDATION_ERROR", "question: must not be blank", [{"field": "question"}])
    check_llm_rate(user)
    passages = retrieval.search(db, question, user, doc_ids=body.doc_ids)
    filtered = retrieval.count_restricted_matches(db, question, user)
    passages, notes = versions.resolve(passages)
    result = qa.answer(question, passages, notes, filtered_restricted=filtered)
    latency_ms = int((time.perf_counter() - started) * 1000)
    query_id = audit.log_query(db, user, question, passages, result, kind="ask", latency_ms=latency_ms)
    return {
        **{k: v for k, v in result.items() if k != "model"},
        "query_id": query_id,
        "passages": [_passage_brief(p) for p in passages],
        "disclaimer": qa.DISCLAIMER,
        "latency_ms": latency_ms,
    }
