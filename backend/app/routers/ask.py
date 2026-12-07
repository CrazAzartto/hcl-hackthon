"""POST /api/ask (§6.10). Owner: Monika — S0 wiring by Sunny so /ask works end to end on stubs."""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import User
from app.schemas import AskRequest, AskResponse
from app.services import audit, qa, retrieval, versions

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    started = time.perf_counter()
    passages = retrieval.search(db, body.question, user, doc_ids=body.doc_ids)
    filtered = retrieval.count_restricted_matches(db, body.question, user)
    passages, notes = versions.resolve(passages)
    result = qa.answer(body.question, passages, notes, filtered_restricted=filtered)
    query_id = audit.log_query(db, user, body.question, passages, result, kind="ask")
    latency_ms = int((time.perf_counter() - started) * 1000)
    return {
        **{k: v for k, v in result.items() if k != "model"},
        "query_id": query_id,
        "passages": [
            {"chunk_id": p["chunk_id"], "rank": p["rank"], "doc_id": p["doc_id"], "doc_title": p["doc_title"],
             "version": p["version"], "section": p["section"], "page_start": p["page_start"], "score_rrf": p["score_rrf"]}
            for p in passages
        ],
        "latency_ms": latency_ms,
    }
