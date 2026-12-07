"""Audit log + feedback endpoints (§6.12–6.14). Owner: Nisarg (Member 4 – Version Management & Compliance). S0: 501 placeholders."""
from fastapi import APIRouter, Depends

from app.auth import get_current_user, require_role
from app.errors import ApiError
from app.models import User
from app.schemas import FeedbackIn

router = APIRouter(tags=["queries"])


@router.get("/queries")
def list_queries(user: User = Depends(require_role("auditor", "admin"))):
    raise ApiError(501, "NOT_IMPLEMENTED", "Monika M5")


@router.get("/queries/{query_id}")
def get_query(query_id: int, user: User = Depends(get_current_user)):
    raise ApiError(501, "NOT_IMPLEMENTED", "Monika M5")


@router.post("/queries/{query_id}/feedback", status_code=201)
def add_feedback(query_id: int, body: FeedbackIn, user: User = Depends(get_current_user)):
    raise ApiError(501, "NOT_IMPLEMENTED", "Monika M5")
