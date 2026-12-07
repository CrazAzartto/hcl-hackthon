"""POST /api/ask end to end on the real synthetic corpus (BM25-only, no LLM key → extractive answers)."""
import json
from pathlib import Path

import pytest

from app.tests.conftest import login

DATA = Path(__file__).resolve().parents[3] / "data"


def ensure_corpus(client, admin) -> None:
    """Upload data/corpus/* through the API once per test session (409 = already there)."""
    rows = json.loads((DATA / "corpus_manifest.json").read_text(encoding="utf-8"))
    rows.sort(key=lambda r: (r["effective_date"] is None, r["effective_date"] or "9999"))
    for row in rows:
        form = {"title": row["title"], "family": row["family"], "visibility": row["visibility"],
                "status": row["status"] if row["status"] != "unknown" else "approved"}
        if row["version"]:
            form["version"] = row["version"]
        if row["effective_date"]:
            form["effective_date"] = row["effective_date"]
        data = (DATA / "corpus" / row["file"]).read_bytes()
        r = client.post("/api/documents", files={"file": (row["file"], data)}, data=form, headers=admin)
        assert r.status_code in (201, 409), r.text


@pytest.fixture(scope="module")
def corpus(client, admin):
    ensure_corpus(client, admin)


def ask(client, headers, question):
    r = client.post("/api/ask", json={"question": question}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_answered_with_citation(client, emp, corpus):
    body = ask(client, emp, "When must travel expense claims be submitted?")
    assert body["status"] in ("answered", "answered_with_conflict")
    assert body["answer_mode"] == "extractive"  # no GROQ key in tests
    assert "15 days" in body["answer"] and "[S" in body["answer"]
    first = body["citations"][0]
    assert first["doc_title"] == "Travel Policy" and first["version"] == "2.0" and first["valid"]
    assert body["disclaimer"] == "Document-grounded information, not legal or compliance approval."
    assert body["query_id"] > 0 and 0 <= body["confidence"] <= 1
    assert all(p["version"] != "1.0" or p["doc_title"] != "Travel Policy" for p in body["passages"])


def test_ambiguous_question_asks_for_clarification(client, emp, corpus):
    body = ask(client, emp, "what's the limit?")
    assert body["status"] == "abstained" and body["abstain_reason"] == "ambiguous_question"
    assert body["clarifying_question"]
    assert body["disclaimer"]


def test_unrelated_question_abstains(client, emp, corpus):
    body = ask(client, emp, "What colour should the spaceship hangar doors be painted?")
    assert body["status"] == "abstained"
    assert body["abstain_reason"] in ("no_supporting_passage", "weak_evidence")


def test_restricted_only_reveals_nothing(client, emp, corpus):
    aud = login(client, "aud1", "aud123")
    question = "Who investigates whistleblower reports and how is the whistleblower identity protected?"
    aud_body = ask(client, aud, question)
    restricted_titles = {"Whistleblower Investigation Procedure"}
    assert any(p["doc_title"] in restricted_titles for p in aud_body["passages"])  # auditor sees it

    emp_body = ask(client, emp, question)
    assert all(p["doc_title"] not in restricted_titles for p in emp_body["passages"])
    assert "Whistleblower Investigation Procedure" not in json.dumps(emp_body)
    if emp_body["status"] == "abstained" and emp_body["abstain_reason"] == "restricted_only":
        assert emp_body["answer"] == "I can't answer from documents available to you."
        assert emp_body["citations"] == []


def test_blank_question_is_422(client, emp):
    r = client.post("/api/ask", json={"question": "   "}, headers=emp)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_ask_requires_auth(client):
    assert client.post("/api/ask", json={"question": "anything"}).status_code == 401


def test_refusal_carries_no_version_notes(client, emp):
    r = client.post("/api/ask", json={"question": "Does the company match my provident fund contributions?"}, headers=emp)
    body = r.json()
    assert r.status_code == 200
    if body["status"] == "abstained":
        assert body["version_notes"] == []
