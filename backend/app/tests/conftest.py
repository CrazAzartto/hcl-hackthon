"""Shared test setup: temp SQLite DB, no embedding model download, no LLM key. Owner: Monika (Member 1 – Backend & System Integration)."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="policylens-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["DISABLE_EMBEDDINGS"] = "true"
os.environ["GROQ_API_KEY"] = ""
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"
os.environ["ASK_RATE_PER_MIN"] = "0"  # tests ask many questions; the limiter has its own test

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    from app.db import SessionLocal
    from app.main import app
    from app.seed import create_users, reset_db

    reset_db()  # users only; ingestion tests upload their own small files
    with SessionLocal() as db:
        create_users(db)
    with TestClient(app) as c:
        yield c


def login(client, username: str, password: str) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def emp(client):
    return login(client, "emp1", "emp123")


@pytest.fixture(scope="session")
def admin(client):
    return login(client, "admin", "admin123")
