"""POST /api/compare (§6.11, FR-05). Owner: Nisarg (Member 4 – Version Management & Compliance).

Any signed-in role may compare two documents it is allowed to see. The service checks access
(404 / 403) and rejects the same document twice (422). Every comparison is written to the audit
log (kind "compare"); the returned query_id points at that record (GET /api/queries/{id}).
"""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import User
from app.schemas import CompareRequest, CompareResponse
from app.services import audit
from app.services import compare as compare_service

router = APIRouter(tags=["compare"])


def audit_question(body: CompareRequest) -> str:
    """What is logged as the 'question': document ids (not titles) and the topic."""
    text = f"Compare document {body.doc_a_id} with document {body.doc_b_id}"
    topic = (body.topic or "").strip()
    return f'{text} on "{topic}"' if topic else text


@router.post("/compare", response_model=CompareResponse)
def compare(body: CompareRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    started = time.perf_counter()
    result = compare_service.compare(db, user, body.doc_a_id, body.doc_b_id, body.topic)
    latency_ms = int((time.perf_counter() - started) * 1000)
    passages, record = compare_service.audit_record(result)
    query_id = audit.log_query(db, user, audit_question(body), passages, record, kind="compare", latency_ms=latency_ms)
    return {**result, "query_id": query_id}
