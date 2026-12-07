"""Hybrid retrieval: ranking, access filter before scoring, superseded handling. BM25-only in tests. Owner: Sunny (Member 3 – RAG & AI Question Answering)."""
import pytest

from app.tests.test_ingest import upload

SECRET = b"Breach Playbook\nVersion: 1.0\nEffective Date: 2025-01-01\n\n3. Escalation\nZorblax incidents are escalated to the CISO within 30 minutes.\n"
CLAIMS_V1 = b"Claims Rules\nVersion: 1.0\nEffective Date: 2023-01-01\n\n4. Claims\nQuuxclaims must be submitted within 30 days of trip completion.\n"
CLAIMS_V2 = b"Claims Rules\nVersion: 2.0\nEffective Date: 2025-04-01\n\n4. Claims\nQuuxclaims must be submitted within 15 days of trip completion.\n"


@pytest.fixture(scope="module")
def docs(client, admin):
    ids = {}
    for name, data, vis in [("secret.txt", SECRET, "restricted"), ("claims1.txt", CLAIMS_V1, "internal"),
                            ("claims2.txt", CLAIMS_V2, "internal")]:
        r = upload(client, admin, name, data, title=name, family="Claims Rules" if "claims" in name else name,
                   visibility=vis)
        assert r.status_code == 201, r.text
        ids[name] = r.json()["id"]
    return ids


def search(client, headers, query, **extra):
    r = client.post("/api/search", json={"query": query, **extra}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_employee_never_sees_restricted(client, emp, docs):
    body = search(client, emp, "How fast are zorblax incidents escalated to the CISO?")
    assert all(p["doc_id"] != docs["secret.txt"] for p in body["passages"])
    assert "zorblax" not in str(body).lower()  # no restricted text anywhere in the response
    assert body["filtered_restricted"] >= 1  # a count, nothing else


def test_auditor_sees_restricted(client, docs):
    from app.tests.conftest import login

    aud = login(client, "aud1", "aud123")
    body = search(client, aud, "How fast are zorblax incidents escalated to the CISO?")
    assert body["passages"][0]["doc_id"] == docs["secret.txt"]
    assert body["filtered_restricted"] == 0


def test_current_version_ranks_before_superseded(client, emp, docs):
    passages = search(client, emp, "When must quuxclaims be submitted?")["passages"]
    assert passages[0]["doc_id"] == docs["claims2.txt"] and passages[0]["status"] == "approved"
    statuses = [p["status"] for p in passages]
    if "superseded" in statuses:  # superseded hits only ever come after all current ones
        assert statuses.index("superseded") > statuses.index("approved")


def test_include_superseded_returns_both_versions(client, emp, docs):
    passages = search(client, emp, "When must quuxclaims be submitted?", include_superseded=True)["passages"]
    assert {docs["claims1.txt"], docs["claims2.txt"]} <= {p["doc_id"] for p in passages}


def test_doc_ids_filter_and_empty_query_handling(client, emp, docs):
    passages = search(client, emp, "quuxclaims submitted", doc_ids=[docs["claims1.txt"]], include_superseded=True)["passages"]
    assert passages and all(p["doc_id"] == docs["claims1.txt"] for p in passages)
    assert search(client, emp, "zzzz qqqq nothing matches")["passages"] == []


def test_restricted_doc_id_filter_does_not_bypass_access(client, emp, docs):
    passages = search(client, emp, "zorblax escalation", doc_ids=[docs["secret.txt"]])["passages"]
    assert passages == []


def test_tokenize_folds_plurals_but_keeps_numbers():
    from app.services.bm25_index import tokenize
    assert tokenize("Meals and Allowances") == tokenize("meal and allowance")
    assert tokenize("policies") == ["policy"]
    assert tokenize("INR 2,000 per 15 days") == ["inr", "2000", "per", "15", "day"]
    assert tokenize("process access") == ["process", "access"]  # "-ss" endings are not plurals
