"""Audit log + feedback API (§6.12–6.14): logging, role checks, filters, feedback 201/404/422."""
import pytest

from app.tests.conftest import login
from app.tests.test_ask_api import ensure_corpus


@pytest.fixture(scope="module")
def aud(client):
    return login(client, "aud1", "aud123")


@pytest.fixture(scope="module")
def emp_query(client, emp, admin):
    ensure_corpus(client, admin)
    r = client.post("/api/ask", json={"question": "When must travel expense claims be submitted?"}, headers=emp)
    assert r.status_code == 200, r.text
    return r.json()


def test_ask_is_logged_with_passages_and_citations(emp_query):
    from app.db import SessionLocal
    from app.models import Citation, Query, QueryPassage

    with SessionLocal() as db:
        q = db.get(Query, emp_query["query_id"])
        assert q.status == emp_query["status"] and q.answer_mode == emp_query["answer_mode"]
        assert q.confidence == emp_query["confidence"] and q.latency_ms is not None
        assert q.answer_text == emp_query["answer"]
        rows = db.query(QueryPassage).filter_by(query_id=q.id).all()
        assert len(rows) == len(emp_query["passages"]) and any(r.used_in_answer for r in rows)
        assert db.query(Citation).filter_by(query_id=q.id).count() == len(emp_query["citations"])


def test_asker_can_view_own_query(client, emp, emp_query):
    r = client.get(f"/api/queries/{emp_query['query_id']}", headers=emp)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["question"] == "When must travel expense claims be submitted?" and body["user"] == "emp1"
    assert body["answer"] == emp_query["answer"] and body["disclaimer"]
    assert body["passages"][0]["text"] and body["passages"][0]["doc_title"]
    assert body["citations"][0]["chunk_id"] == emp_query["citations"][0]["chunk_id"]


def test_employee_cannot_view_someone_elses_query(client, emp, aud):
    own = client.post("/api/ask", json={"question": "How many days of annual leave do employees get?"}, headers=aud).json()
    r = client.get(f"/api/queries/{own['query_id']}", headers=emp)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


def test_auditor_can_view_any_query(client, aud, emp_query):
    assert client.get(f"/api/queries/{emp_query['query_id']}", headers=aud).status_code == 200


def test_restricted_passages_are_masked_for_employee_viewer(client, emp):
    """An employee's own query can't contain restricted passages, so simulate a later visibility change."""
    from app.db import SessionLocal
    from app.models import Document, QueryPassage

    q = client.post("/api/ask", json={"question": "Can employees work remotely with manager approval?"}, headers=emp).json()
    with SessionLocal() as db:
        chunk_id = db.query(QueryPassage).filter_by(query_id=q["query_id"]).order_by(QueryPassage.rank).first().chunk_id
        from app.models import Chunk
        doc = db.get(Document, db.get(Chunk, chunk_id).document_id)
        old, doc.visibility = doc.visibility, "restricted"
        db.commit()
        try:
            body = client.get(f"/api/queries/{q['query_id']}", headers=emp).json()
            first = next(p for p in body["passages"] if p["chunk_id"] == chunk_id)
            assert first["text"] == "[restricted passage]" and first["doc_title"] is None
            assert doc.title not in str(body["passages"])
        finally:
            doc.visibility = old
            db.commit()


def test_list_requires_auditor(client, emp):
    r = client.get("/api/queries", headers=emp)
    assert r.status_code == 403


def test_list_filters_and_pagination(client, aud, emp_query):
    body = client.get("/api/queries", headers=aud).json()
    assert body["total"] >= 1 and len(body["items"]) <= 20
    item = body["items"][0]
    assert set(item) == {"query_id", "user", "question", "status", "answer_mode", "confidence", "rating", "created_at"}

    abstained = client.get("/api/queries?status=abstained", headers=aud).json()
    assert all(i["status"] == "abstained" for i in abstained["items"])
    assert client.get("/api/queries?status=bogus", headers=aud).status_code == 422
    assert client.get("/api/queries?page=0", headers=aud).status_code == 422
    assert client.get("/api/queries?page=999", headers=aud).json()["items"] == []


def test_feedback_201_then_rating_filter(client, emp, aud, emp_query):
    qid = emp_query["query_id"]
    r = client.post(f"/api/queries/{qid}/feedback", json={"rating": "down", "issue": "outdated", "comment": "cites v1"},
                    headers=emp)
    assert r.status_code == 201 and r.json()["feedback_id"] > 0

    detail = client.get(f"/api/queries/{qid}", headers=aud).json()
    assert detail["feedback"][-1]["rating"] == "down" and detail["feedback"][-1]["comment"] == "cites v1"

    down = client.get("/api/queries?rating=down", headers=aud).json()
    assert qid in [i["query_id"] for i in down["items"]]
    assert next(i for i in down["items"] if i["query_id"] == qid)["rating"] == "down"

    client.post(f"/api/queries/{qid}/feedback", json={"rating": "up"}, headers=aud)  # latest rating wins
    assert qid not in [i["query_id"] for i in client.get("/api/queries?rating=down", headers=aud).json()["items"]]


def test_feedback_404_and_validation(client, emp, emp_query):
    assert client.post("/api/queries/999999/feedback", json={"rating": "up"}, headers=emp).status_code == 404
    qid = emp_query["query_id"]
    assert client.post(f"/api/queries/{qid}/feedback", json={"rating": "meh"}, headers=emp).status_code == 422
    long = {"rating": "down", "comment": "x" * 1001}
    assert client.post(f"/api/queries/{qid}/feedback", json=long, headers=emp).status_code == 422


def test_feedback_forbidden_on_others_query(client, emp, aud):
    other = client.post("/api/ask", json={"question": "How many days of sick leave do employees get?"}, headers=aud).json()
    r = client.post(f"/api/queries/{other['query_id']}/feedback", json={"rating": "up"}, headers=emp)
    assert r.status_code == 403


def test_detail_404(client, aud):
    r = client.get("/api/queries/999999", headers=aud)
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
