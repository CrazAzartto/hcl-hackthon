"""POST /api/compare (§6.11). Owner: Nisarg (Member 4 – Version Management & Compliance). S0 wiring calls the compare stub.

Flow: validate → compare.compare (access-checked: 404 missing doc, 403 restricted doc for an employee)
→ audit.log_query(kind="compare") → §6.11 response with query_id.
The audit row stores the compared section chunk ids (not their text), so a reviewer can replay it.
"""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import check_llm_rate, get_current_user
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.schemas import CompareRequest, CompareResponse
from app.services import audit
from app.services import compare as compare_service

router = APIRouter(tags=["compare"])


def _question(result: dict, topic: str | None) -> str:
    """Human-readable audit text, e.g. 'Compare Travel Policy v1.0 vs Travel Policy v2.0 — topic: claims'."""
    def label(doc: dict) -> str:
        return f"{doc['title']} v{doc['version']}" if doc.get("version") else doc["title"]

    text = f"Compare {label(result['doc_a'])} vs {label(result['doc_b'])}"
    return f"{text} — topic: {topic}" if topic else text


def _logged_passages(rows: list[dict]) -> list[dict]:
    """Each compared section's first chunk, in row order, in the shape audit.log_query expects."""
    passages, seen = [], set()
    for row in rows:
        for chunk_id in (row["chunk_a"], row["chunk_b"]):
            if chunk_id is not None and chunk_id not in seen:
                seen.add(chunk_id)
                passages.append({"chunk_id": chunk_id, "rank": len(passages) + 1, "score_rrf": 0.0})
    return passages


@router.post("/compare", response_model=CompareResponse)
def compare(body: CompareRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    started = time.perf_counter()
    if body.doc_a_id == body.doc_b_id:
        raise ApiError(422, "VALIDATION_ERROR", "doc_b_id: must be a different document from doc_a_id",
                       [{"field": "doc_b_id", "issue": "same as doc_a_id"}])
    topic = (body.topic or "").strip() or None
    check_llm_rate(user)
    result = compare_service.compare(db, user, body.doc_a_id, body.doc_b_id, topic)
    latency_ms = int((time.perf_counter() - started) * 1000)
    query_id = audit.log_query(db, user, _question(result, topic), _logged_passages(result["rows"]), result,
                               kind="compare", latency_ms=latency_ms)
    return {**{k: v for k, v in result.items() if k != "model"}, "query_id": query_id}
