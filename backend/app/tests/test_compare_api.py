"""POST /api/compare (§6.11): response shape, validation, access control, audit logging."""
import pytest

from app.db import SessionLocal
from app.models import Document, Query
from app.tests.conftest import login
from app.tests.test_ask_api import ensure_corpus


@pytest.fixture(scope="module")
def corpus(client, admin):
    ensure_corpus(client, admin)


def _doc_id(title: str, version: str | None = None) -> int:
    with SessionLocal() as db:
        q = db.query(Document).filter_by(title=title)
        if version is not None:
            q = q.filter_by(version=version)
        return q.first().id


def test_compare_travel_v1_v2_shape(client, emp, corpus):
    v1, v2 = _doc_id("Travel Policy", "1.0"), _doc_id("Travel Policy", "2.0")
    r = client.post("/api/compare", json={"doc_a_id": v1, "doc_b_id": v2, "topic": "claim submission deadline"},
                    headers=emp)
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"query_id", "doc_a", "doc_b", "rows", "summary", "summary_mode"}
    assert body["query_id"] > 0
    assert body["doc_a"] == {"id": v1, "title": "Travel Policy", "version": "1.0"}
    assert body["summary_mode"] == "rule" and "'30' → '15'" in body["summary"]
    row = next(r for r in body["rows"] if r["change"] == "modified")
    assert set(row) == {"section_a", "section_b", "similarity", "change", "text_a", "text_b", "diff",
                        "chunk_a", "chunk_b"}
    assert {"op": "delete", "text": "30"} in row["diff"] and {"op": "insert", "text": "15"} in row["diff"]

    with SessionLocal() as db:  # logged as a compare query, with the summary as its answer
        logged = db.get(Query, body["query_id"])
        assert logged.kind == "compare" and logged.answer_text == body["summary"]
        assert logged.question == "Compare Travel Policy v1.0 vs Travel Policy v2.0 — topic: claim submission deadline"


def test_compare_same_document_is_422(client, emp, corpus):
    v2 = _doc_id("Travel Policy", "2.0")
    r = client.post("/api/compare", json={"doc_a_id": v2, "doc_b_id": v2}, headers=emp)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_compare_missing_fields_is_422(client, emp):
    r = client.post("/api/compare", json={"doc_a_id": 1}, headers=emp)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_compare_missing_document_is_404(client, emp, corpus):
    r = client.post("/api/compare", json={"doc_a_id": _doc_id("Travel Policy", "2.0"), "doc_b_id": 999999},
                    headers=emp)
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_employee_cannot_compare_restricted_document(client, emp, corpus):
    restricted = _doc_id("Whistleblower Investigation Procedure")
    r = client.post("/api/compare", json={"doc_a_id": _doc_id("Travel Policy", "2.0"), "doc_b_id": restricted},
                    headers=emp)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
    assert "Whistleblower" not in r.text


def test_auditor_can_compare_restricted_document(client, corpus):
    aud = login(client, "aud1", "aud123")
    restricted = _doc_id("Whistleblower Investigation Procedure")
    r = client.post("/api/compare", json={"doc_a_id": _doc_id("Code of Conduct"), "doc_b_id": restricted},
                    headers=aud)
    assert r.status_code == 200, r.text


def test_compare_requires_login(client):
    r = client.post("/api/compare", json={"doc_a_id": 1, "doc_b_id": 2})
    assert r.status_code == 401
