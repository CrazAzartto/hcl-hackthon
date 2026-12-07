"""FR-07: restricted documents never reach an employee — list, detail, chunks, sections, search. Owner: Nisarg (Member 4 – Version Management & Compliance)."""
import pytest

from app.tests.conftest import login
from app.tests.test_ingest import upload

HIDDEN = b"Vault Procedure\nVersion: 1.0\nEffective Date: 2025-01-01\n\n2. Keys\nThe glimmerkey rotation happens every 7 days.\n"


@pytest.fixture(scope="module")
def secret_id(client, admin):
    r = upload(client, admin, "vault.txt", HIDDEN, title="Vault Procedure", family="Vault Procedure", visibility="restricted")
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_employee_list_excludes_restricted(client, emp, secret_id):
    ids = [d["id"] for d in client.get("/api/documents", headers=emp).json()["items"]]
    assert secret_id not in ids
    assert all(f["family"] != "Vault Procedure" for f in client.get("/api/families", headers=emp).json())


def test_employee_detail_and_chunks_forbidden(client, emp, secret_id):
    for path in (f"/api/documents/{secret_id}", f"/api/documents/{secret_id}/chunks"):
        r = client.get(path, headers=emp)
        assert r.status_code == 403 and "glimmerkey" not in r.text.lower()


def test_employee_search_never_returns_restricted_chunks(client, emp, secret_id):
    r = client.post("/api/search", json={"query": "glimmerkey rotation", "include_superseded": True}, headers=emp)
    assert all(p["doc_id"] != secret_id for p in r.json()["passages"])
    assert "glimmerkey" not in r.text.lower()


def test_get_sections_forbidden_for_employee(client, secret_id):
    from app.db import SessionLocal
    from app.errors import ApiError
    from app.models import User
    from app.services.versions import get_sections

    with SessionLocal() as db:
        emp_user = db.query(User).filter_by(username="emp1").one()
        aud_user = db.query(User).filter_by(username="aud1").one()
        with pytest.raises(ApiError) as exc:
            get_sections(db, secret_id, emp_user)
        assert exc.value.status == 403
        assert get_sections(db, secret_id, aud_user)[0]["section"]


def test_auditor_can_read_restricted(client, secret_id):
    aud = login(client, "aud1", "aud123")
    assert client.get(f"/api/documents/{secret_id}/chunks", headers=aud).status_code == 200
