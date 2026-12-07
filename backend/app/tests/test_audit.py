"""Audit logging (FR-08, ARCHITECTURE §5, §7.5). Owner: Nisarg (Member 4 – Version Management & Compliance).

Service tests call audit.log_query directly; API tests go through /ask, /compare and /queries.
"""
import pytest

from app.services import audit
from app.tests.conftest import login
from app.tests.test_ingest import upload


@pytest.fixture(scope="module")
def db(client):
    from app.db import SessionLocal

    with SessionLocal() as session:
        yield session


@pytest.fixture(scope="module")
def emp_user(db):
    from app.models import User

    return db.query(User).filter_by(username="emp1").one()


@pytest.fixture(scope="module")
def aud(client):
    return login(client, "aud1", "aud123")


def ask_result(**overrides) -> dict:
    result = {
        "status": "answered_with_conflict", "answer_mode": "llm", "answer": "Claims within 15 days [S1].",
        "abstain_reason": None, "confidence": 0.81, "model": "test-model",
        "citations": [{"marker": "S1", "chunk_id": 501, "quote": "q" * 500, "valid": True},
                      {"marker": "S2", "chunk_id": 502, "quote": "bad", "valid": False}],
        "version_notes": [{"kind": "conflict", "message": "A says 1; B says 2.", "doc_ids": [1, 2], "chunk_ids": [501, 503]}],
    }
    result.update(overrides)
    return result


PASSAGES = [{"chunk_id": 501, "rank": 1, "score_rrf": 0.03, "text": "SECRET PASSAGE TEXT"},
            {"chunk_id": 502, "rank": 2, "score_rrf": 0.02, "text": "SECRET PASSAGE TEXT"},
            {"chunk_id": 503, "rank": 3, "score_rrf": 0.01, "text": "SECRET PASSAGE TEXT"}]


# ================================================================== service
def test_log_ask_records_who_what_when_and_outcome(db, emp_user):
    from app.models import Citation, Query, QueryPassage

    qid = audit.log_query(db, emp_user, "When are claims due?", PASSAGES, ask_result(), kind="ask", latency_ms=42)
    q = db.get(Query, qid)
    assert (q.user_id, q.kind, q.question) == (emp_user.id, "ask", "When are claims due?")
    assert q.created_at is not None and q.latency_ms == 42 and q.model == "test-model"
    assert (q.status, q.answer_mode, q.confidence) == ("answered_with_conflict", "llm", 0.81)
    assert q.answer_text == "Claims within 15 days [S1]."
    assert q.version_notes[0]["doc_ids"] == [1, 2]  # source documents of the conflict
    rows = {r.chunk_id: r for r in db.query(QueryPassage).filter_by(query_id=qid)}
    assert set(rows) == {501, 502, 503}
    assert rows[501].used_in_answer and not rows[502].used_in_answer  # invalid citation is not "used"
    cites = db.query(Citation).filter_by(query_id=qid).order_by(Citation.id).all()
    assert [c.marker for c in cites] == ["S1", "S2"] and len(cites[0].quote) == audit.QUOTE_MAX


def test_passage_text_is_never_stored(db, emp_user):
    from app.models import Citation, Query, QueryPassage

    qid = audit.log_query(db, emp_user, "q", PASSAGES, ask_result(citations=[]), kind="ask")
    stored = [str(v) for q in db.query(Query).filter_by(id=qid) for v in vars(q).values()]
    stored += [str(v) for r in db.query(QueryPassage).filter_by(query_id=qid) for v in vars(r).values()]
    stored += [str(v) for r in db.query(Citation).filter_by(query_id=qid) for v in vars(r).values()]
    assert not any("SECRET PASSAGE TEXT" in s for s in stored)


def test_log_abstained_ask(db, emp_user):
    from app.models import Query

    result = ask_result(status="abstained", answer_mode="abstained", abstain_reason="restricted_only",
                        answer="I can't answer from documents available to you.", citations=[], version_notes=[])
    q = db.get(Query, audit.log_query(db, emp_user, "secret?", [], result))
    assert (q.status, q.answer_mode, q.abstain_reason) == ("abstained", "abstained", "restricted_only")


def test_log_compare_maps_summary_and_rule_mode(db, emp_user):
    from app.models import Citation, Query

    record = {"summary": "Version comparison ... '30' → '15'", "summary_mode": "rule", "version_notes": [],
              "citations": [{"marker": "A1", "chunk_id": 11, "quote": "30", "valid": True}]}
    qid = audit.log_query(db, emp_user, "Compare document 1 with document 2", [{"chunk_id": 11, "rank": 1, "score_rrf": 0.5}],
                          record, kind="compare")
    q = db.get(Query, qid)
    assert (q.kind, q.status, q.answer_mode, q.answer_text) == ("compare", "answered", "extractive", record["summary"])
    assert db.query(Citation).filter_by(query_id=qid).one().marker == "A1"


def test_log_search_has_no_answer(db, emp_user):
    from app.models import Query, QueryPassage

    qid = audit.log_query(db, emp_user, "claims", PASSAGES[:2], {}, kind="search")
    q = db.get(Query, qid)
    assert (q.kind, q.answer_text, q.status, q.answer_mode) == ("search", None, None, None)
    assert db.query(QueryPassage).filter_by(query_id=qid).count() == 2


def test_duplicate_chunks_logged_once(db, emp_user):
    from app.models import QueryPassage

    qid = audit.log_query(db, emp_user, "dup", PASSAGES[:1] * 3, ask_result(citations=[]))
    assert db.query(QueryPassage).filter_by(query_id=qid).count() == 1


def test_unknown_kind_rejected_and_nothing_written(db, emp_user):
    from app.models import Query

    before = db.query(Query).count()
    with pytest.raises(ValueError):
        audit.log_query(db, emp_user, "q", PASSAGES, ask_result(), kind="upload")
    assert db.query(Query).count() == before


def test_failure_rolls_back_the_whole_record(db, emp_user):
    from app.models import Query

    before = db.query(Query).count()
    broken = [{"chunk_id": 1, "rank": 1, "score_rrf": "not-a-number"}]
    with pytest.raises(ValueError):
        audit.log_query(db, emp_user, "q", broken, ask_result(citations=[]))
    assert db.query(Query).count() == before


# ================================================================== API: history, details, feedback, authorization
SOURCE = (b"Kestrel Remote Policy\nVersion: 1.0\nEffective Date: 2024-01-01\n\n"
          b"1. Days\nKestrel staff may work remotely 2 days per week.\n\n2. Equipment\nKestrel laptops must use the VPN.\n")
SOURCE_V2 = (b"Kestrel Remote Policy\nVersion: 2.0\nEffective Date: 2025-01-01\n\n"
             b"1. Days\nKestrel staff may work remotely 3 days per week.\n\n2. Equipment\nKestrel laptops must use the VPN.\n")


@pytest.fixture(scope="module")
def kestrel(client, admin):
    ids = []
    for name, data, version, eff in (("kestrel1.txt", SOURCE, "1.0", "2024-01-01"), ("kestrel2.txt", SOURCE_V2, "2.0", "2025-01-01")):
        r = upload(client, admin, name, data, title="Kestrel Remote Policy", family="Kestrel Remote Policy",
                   version=version, effective_date=eff, visibility="internal")
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    return ids


@pytest.fixture(scope="module")
def logged(client, emp, kestrel):
    ask = client.post("/api/ask", json={"question": "How many kestrel remote days per week?"}, headers=emp).json()
    comp = client.post("/api/compare", json={"doc_a_id": kestrel[0], "doc_b_id": kestrel[1]}, headers=emp).json()
    return {"ask": ask["query_id"], "compare": comp["query_id"]}


def test_ask_and_compare_appear_in_history(client, aud, logged):
    items = []
    for page in (1, 2, 3):
        items += client.get(f"/api/queries?page={page}", headers=aud).json()["items"]
    ids = {i["query_id"] for i in items}
    assert {logged["ask"], logged["compare"]} <= ids


def test_history_requires_auditor_or_admin(client, emp, admin, aud):
    assert client.get("/api/queries", headers=emp).status_code == 403
    assert client.get("/api/queries", headers=aud).status_code == 200
    assert client.get("/api/queries", headers=admin).status_code == 200
    assert client.get("/api/queries").status_code == 401


def test_query_details_for_asker_and_reviewers(client, emp, aud, logged):
    for headers in (emp, aud):
        r = client.get(f"/api/queries/{logged['compare']}", headers=headers)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["kind"] == "compare" and body["user"] == "emp1"
        assert body["passages"] and all(p["doc_title"] == "Kestrel Remote Policy" for p in body["passages"])
        assert "'2' → '3'" in body["answer"]
    ask = client.get(f"/api/queries/{logged['ask']}", headers=emp).json()
    assert ask["kind"] == "ask" and ask["question"] == "How many kestrel remote days per week?"


def test_query_detail_missing_is_404(client, aud):
    assert client.get("/api/queries/987654", headers=aud).status_code == 404


def test_employee_cannot_read_or_rate_another_users_query(client, emp, aud, kestrel):
    other = client.post("/api/compare", json={"doc_a_id": kestrel[0], "doc_b_id": kestrel[1]}, headers=aud).json()["query_id"]
    assert client.get(f"/api/queries/{other}", headers=emp).status_code == 403
    assert client.post(f"/api/queries/{other}/feedback", json={"rating": "up"}, headers=emp).status_code == 403


def test_feedback_on_comparison(client, emp, aud, logged):
    from app.db import SessionLocal
    from app.models import Feedback

    r = client.post(f"/api/queries/{logged['compare']}/feedback",
                    json={"rating": "down", "issue": "outdated", "comment": "check v2"}, headers=emp)
    assert r.status_code == 201, r.text
    fid = r.json()["feedback_id"]
    with SessionLocal() as s:
        fb = s.get(Feedback, fid)
        assert (fb.query_id, fb.rating, fb.issue, fb.comment) == (logged["compare"], "down", "outdated", "check v2")
    detail = client.get(f"/api/queries/{logged['compare']}", headers=aud).json()
    assert any(f["feedback_id"] == fid for f in detail["feedback"])
    assert client.post(f"/api/queries/{logged['compare']}/feedback", json={"rating": "meh"}, headers=emp).status_code == 422
    assert client.post("/api/queries/987654/feedback", json={"rating": "up"}, headers=emp).status_code == 404
