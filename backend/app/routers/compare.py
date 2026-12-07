"""POST /api/compare (§6.11). Owner: Nisarg (Member 4 – Version Management & Compliance). S0 wiring calls the compare stub."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import User
from app.schemas import CompareRequest, CompareResponse
from app.services import compare as compare_service

router = APIRouter(tags=["compare"])


@router.post("/compare", response_model=CompareResponse)
def compare(body: CompareRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    result = compare_service.compare(db, user, body.doc_a_id, body.doc_b_id, body.topic)
    return {**result, "query_id": 0}
