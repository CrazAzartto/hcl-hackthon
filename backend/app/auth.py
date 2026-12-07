"""Authentication + authorisation. Owner: Monika (Member 1 – Backend & System Integration).

Flow:
  POST /api/auth/login  → authenticate() → create_token()      (routers/auth.py)
  every protected route → Depends(get_current_user)            401 if token missing/invalid/expired
  role-limited routes   → Depends(require_role("auditor", ...)) 403 if the role is not allowed

- Passwords: bcrypt. Unknown usernames still run a bcrypt check, so response time
  does not reveal which usernames exist.
- Tokens: JWT HS256, 8 h, claims sub (user id), role, iat, exp. The role used for
  checks always comes from the database, never from the token.
- Brute force: 5 failed logins per username+client within 5 minutes → 429.
- Cost/abuse: LLM-backed endpoints (/ask, /compare) allow ASK_RATE_PER_MIN calls per user per minute → 429.
- On Vercel (VERCEL env set): a weak JWT_SECRET stops start-up, and the client IP comes from the
  edge-set x-real-ip header (request.client is Vercel's internal proxy, shared by every caller).
"""
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.errors import ApiError
from app.models import User

log = logging.getLogger("policylens.auth")

_bearer = HTTPBearer(auto_error=False)
_ALGORITHM = "HS256"

# Weak-secret warning: tokens signed with a guessable key can be forged.
_WEAK_SECRETS = {"", "change-me", "change-me-in-env", "secret"}
_ON_VERCEL = bool(os.environ.get("VERCEL"))
if settings.jwt_secret in _WEAK_SECRETS or len(settings.jwt_secret) < 32:
    if _ON_VERCEL:  # a deployed API must never sign tokens with a guessable key
        raise RuntimeError("JWT_SECRET is missing or weak; set a random value of 32+ characters.")
    log.warning(
        "JWT_SECRET is missing or weak. Set a random value of 32+ characters in backend/.env "
        '(python -c "import secrets; print(secrets.token_urlsafe(32))").'
    )

# A real bcrypt hash used when the username does not exist (constant-time-ish login).
_DUMMY_HASH = bcrypt.hashpw(b"policylens-dummy-password", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(hours=settings.jwt_expire_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALGORITHM)


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        verify_password(password, _DUMMY_HASH)  # same cost as a real check
        return None
    return user if verify_password(password, user.password_hash) else None


# ---------- login throttling (in-memory; one process is enough for the demo) ----------
MAX_FAILED_LOGINS = 5
LOCKOUT_WINDOW_S = 300

_failures: dict[str, list[float]] = {}
_lock = threading.Lock()


def client_ip(request) -> str:
    """Caller IP for throttling. Behind Vercel's edge, request.client is the proxy, so use x-real-ip
    (set by Vercel itself, not by the caller). Locally, use the socket address."""
    if _ON_VERCEL:
        ip = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if ip:
            return ip
    return request.client.host if request.client else "unknown"


def _key(username: str, client: str) -> str:
    return f"{username.lower()}|{client}"


def check_login_allowed(username: str, client: str) -> None:
    """Raise 429 if this username+client has too many recent failures."""
    now = time.monotonic()
    with _lock:
        recent = [t for t in _failures.get(_key(username, client), []) if now - t < LOCKOUT_WINDOW_S]
        _failures[_key(username, client)] = recent
        if len(recent) >= MAX_FAILED_LOGINS:
            retry_after = int(LOCKOUT_WINDOW_S - (now - recent[0])) + 1
            raise ApiError(
                429,
                "RATE_LIMITED",
                f"too many failed sign-in attempts; try again in {retry_after} seconds",
                [{"retry_after_s": retry_after}],
            )


def record_login_failure(username: str, client: str) -> None:
    with _lock:
        _failures.setdefault(_key(username, client), []).append(time.monotonic())


def clear_login_failures(username: str, client: str) -> None:
    with _lock:
        _failures.pop(_key(username, client), None)


def reset_login_throttle() -> None:
    """Tests only."""
    with _lock:
        _failures.clear()
        _calls.clear()


# ---------- per-user limit for LLM-backed endpoints (protects the Groq quota) ----------
ASK_WINDOW_S = 60
_calls: dict[int, list[float]] = {}


def check_llm_rate(user: User) -> None:
    """Raise 429 if this user made ASK_RATE_PER_MIN LLM-backed calls in the last minute (per instance)."""
    limit = settings.ask_rate_per_min
    if limit <= 0:
        return
    now = time.monotonic()
    with _lock:
        recent = [t for t in _calls.get(user.id, []) if now - t < ASK_WINDOW_S]
        if len(recent) >= limit:
            retry_after = int(ASK_WINDOW_S - (now - recent[0])) + 1
            _calls[user.id] = recent
            raise ApiError(429, "RATE_LIMITED", f"too many questions; try again in {retry_after} seconds",
                           [{"retry_after_s": retry_after}])
        recent.append(now)
        _calls[user.id] = recent


# ---------- request dependencies ----------
def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise ApiError(401, "UNAUTHORIZED", "missing bearer token")
    try:
        payload = jwt.decode(
            creds.credentials,
            settings.jwt_secret,
            algorithms=[_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "UNAUTHORIZED", "token expired")
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise ApiError(401, "UNAUTHORIZED", "invalid token")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "user no longer exists")
    return user


def require_role(*roles: str):
    """Dependency factory: Depends(require_role("auditor", "admin"))."""

    def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ApiError(403, "FORBIDDEN", f"requires role: {', '.join(roles)}")
        return user

    return _check
