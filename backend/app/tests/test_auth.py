"""Auth flow: login, token validation, role guards, brute-force throttling. Owner: Monika (Member 1 – Backend & System Integration)."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.auth import MAX_FAILED_LOGINS, reset_login_throttle
from app.config import settings
from app.tests.conftest import login


@pytest.fixture(autouse=True)
def _clean_throttle():
    reset_login_throttle()
    yield
    reset_login_throttle()


@pytest.fixture(scope="module")
def aud(client):
    return login(client, "aud1", "aud123")


def _token(sub, exp_delta=timedelta(hours=1), secret=None):
    payload = {"sub": sub, "role": "admin", "exp": datetime.now(timezone.utc) + exp_delta}
    return {"Authorization": f"Bearer {jwt.encode(payload, secret or settings.jwt_secret, algorithm='HS256')}"}


# ---------- login ----------
@pytest.mark.parametrize("username,password,role", [("emp1", "emp123", "employee"), ("aud1", "aud123", "auditor"), ("admin", "admin123", "admin")])
def test_login_returns_token_and_user(client, username, password, role):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token_type"] == "bearer" and body["access_token"]
    assert body["user"] == {"id": body["user"]["id"], "username": username, "role": role}
    assert "password_hash" not in body["user"]


def test_unknown_user_and_wrong_password_look_the_same(client):
    a = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    b = client.post("/api/auth/login", json={"username": "emp1", "password": "wrong"})
    assert a.status_code == b.status_code == 401
    assert a.json()["error"]["message"] == b.json()["error"]["message"]


def test_login_validation_error(client):
    r = client.post("/api/auth/login", json={"username": "", "password": ""})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_repeated_failures_are_rate_limited_then_reset_on_success(client):
    for _ in range(MAX_FAILED_LOGINS):
        assert client.post("/api/auth/login", json={"username": "aud1", "password": "bad"}).status_code == 401
    locked = client.post("/api/auth/login", json={"username": "aud1", "password": "aud123"})
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "RATE_LIMITED"
    reset_login_throttle()
    assert client.post("/api/auth/login", json={"username": "aud1", "password": "aud123"}).status_code == 200


# ---------- token validation ----------
def test_me_returns_current_user(client, emp):
    r = client.get("/api/auth/me", headers=emp)
    assert r.status_code == 200 and r.json()["username"] == "emp1" and r.json()["role"] == "employee"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer not-a-jwt"},
        _token("1", secret="a-different-secret-that-is-at-least-32-bytes"),
        _token("not-an-int"),
        _token("99999"),
        _token("1", exp_delta=timedelta(minutes=-5)),
    ],
    ids=["missing", "garbage", "wrong-secret", "bad-sub", "deleted-user", "expired"],
)
def test_bad_tokens_are_401_never_500(client, headers):
    r = client.get("/api/auth/me", headers=headers)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_role_comes_from_database_not_token(client):
    # emp1 has id 1 in the seed; a token claiming "admin" must not grant admin rights.
    forged = _token("1")
    assert client.get("/api/metrics", headers=forged).status_code == 403


# ---------- role guards (ARCHITECTURE §8) ----------
# Uses a document id that never exists, so an allowed DELETE/PATCH can't change the shared test DB.
MISSING_DOC = 999_999

def test_employee_is_forbidden_from_admin_and_auditor_routes(client, emp):
    assert client.get("/api/metrics", headers=emp).status_code == 403
    assert client.get("/api/queries", headers=emp).status_code == 403
    assert client.delete(f"/api/documents/{MISSING_DOC}", headers=emp).status_code == 403
    assert client.patch(f"/api/documents/{MISSING_DOC}", json={"status": "superseded"}, headers=emp).status_code == 403


def test_auditor_passes_auditor_guard_but_not_admin_guard(client, aud):
    assert client.get("/api/metrics", headers=aud).status_code != 403
    assert client.get("/api/queries", headers=aud).status_code != 403
    assert client.delete(f"/api/documents/{MISSING_DOC}", headers=aud).status_code == 403


def test_admin_passes_admin_guard(client, admin):
    assert client.delete(f"/api/documents/{MISSING_DOC}", headers=admin).status_code != 403
