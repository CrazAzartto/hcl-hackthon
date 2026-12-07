"""POST /api/auth/login, GET /api/auth/me. Owner: Monika (Member 1 – Backend & System Integration)."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth import (
    authenticate,
    check_login_allowed,
    clear_login_failures,
    create_token,
    get_current_user,
    record_login_failure,
)
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.schemas import LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    username = body.username.strip()
    client = request.client.host if request.client else "unknown"
    check_login_allowed(username, client)

    user = authenticate(db, username, body.password)
    if user is None:
        record_login_failure(username, client)
        # Same message for unknown user and wrong password (no username enumeration).
        raise ApiError(401, "UNAUTHORIZED", "invalid username or password")

    clear_login_failures(username, client)
    return LoginResponse(access_token=create_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)
