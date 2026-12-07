"""GET /api/metrics (§6.15). Owner: Satya (Member 5 – Frontend, Evaluation & Documentation). S0: 501 placeholder."""
from fastapi import APIRouter, Depends

from app.auth import require_role
from app.errors import ApiError
from app.models import User

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
def metrics(user: User = Depends(require_role("auditor", "admin"))):
    raise ApiError(501, "NOT_IMPLEMENTED", "Monika M9")
