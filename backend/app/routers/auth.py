"""POST /api/auth/login, GET /api/auth/me. Owner: Sunny."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import authenticate, create_token, get_current_user
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.schemas import LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = authenticate(db, body.username, body.password)
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "invalid username or password")
    return LoginResponse(access_token=create_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)
