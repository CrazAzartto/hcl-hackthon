"""Security hardening: LLM rate limit, client IP behind Vercel, ADMIN_PASSWORD override. Owner: Monika (Member 1 – Backend & System Integration)."""
from types import SimpleNamespace

import pytest

from app import auth
from app.auth import client_ip, reset_login_throttle
from app.config import settings
from app.tests.conftest import login


@pytest.fixture(autouse=True)
def _clean():
    reset_login_throttle()
    yield
    reset_login_throttle()


def test_ask_rate_limit_returns_429(client, emp, monkeypatch):
    monkeypatch.setattr(settings, "ask_rate_per_min", 2)
    for _ in range(2):
        assert client.post("/api/ask", json={"question": "When must claims be submitted?"}, headers=emp).status_code == 200
    r = client.post("/api/ask", json={"question": "When must claims be submitted?"}, headers=emp)
    assert r.status_code == 429 and r.json()["error"]["code"] == "RATE_LIMITED"
    assert r.json()["error"]["details"][0]["retry_after_s"] >= 1


def test_rate_limit_is_per_user(client, emp, monkeypatch):
    monkeypatch.setattr(settings, "ask_rate_per_min", 1)
    assert client.post("/api/ask", json={"question": "leave days"}, headers=emp).status_code == 200
    aud = login(client, "aud1", "aud123")
    assert client.post("/api/ask", json={"question": "leave days"}, headers=aud).status_code == 200


def test_rate_limit_off_when_zero(client, emp, monkeypatch):
    monkeypatch.setattr(settings, "ask_rate_per_min", 0)
    for _ in range(3):
        assert client.post("/api/ask", json={"question": "leave days"}, headers=emp).status_code == 200


def _request(headers: dict, host: str = "10.0.0.1"):
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_client_ip_uses_socket_address_locally(monkeypatch):
    monkeypatch.setattr(auth, "_ON_VERCEL", False)
    # A caller-supplied header must not change the throttling key outside Vercel.
    assert client_ip(_request({"x-real-ip": "1.2.3.4"})) == "10.0.0.1"


def test_client_ip_uses_edge_header_on_vercel(monkeypatch):
    monkeypatch.setattr(auth, "_ON_VERCEL", True)
    assert client_ip(_request({"x-real-ip": "1.2.3.4"})) == "1.2.3.4"
    assert client_ip(_request({"x-forwarded-for": "5.6.7.8, 10.0.0.9"})) == "5.6.7.8"
    assert client_ip(_request({})) == "10.0.0.1"


def test_admin_password_override(client, monkeypatch):
    from app.seed import apply_admin_password

    monkeypatch.setattr(settings, "admin_password", "")
    assert apply_admin_password() is False
    monkeypatch.setattr(settings, "admin_password", "a-new-long-admin-password")
    try:
        assert apply_admin_password() is True
        assert apply_admin_password() is False  # already applied
        assert client.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).status_code == 401
        login(client, "admin", "a-new-long-admin-password")
    finally:
        monkeypatch.setattr(settings, "admin_password", "admin123")
        apply_admin_password()  # restore the demo password for the other tests
