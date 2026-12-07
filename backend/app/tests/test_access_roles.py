"""Access control role matrix (FR-07, ARCHITECTURE §8). Owner: Nisarg (Member 4 – Version Management & Compliance).

employee: public + internal.  auditor / admin: public + internal + restricted.  Unknown role: public only.
Every endpoint that can return document content is checked, including the indirect ones
(search, ask, compare, families, query history). Restricted text must never appear in a response
to someone who can't see the document.
"""
import pytest

from app.models import User
from app.services.access import allowed_visibilities, can_view
from app.tests.conftest import login
from app.tests.test_ingest import upload

SECRET_WORD = "zircolith"
DOCS = {
    "public": (b"Lumen Public Notice\nVersion: 1.0\nEffective Date: 2024-01-01\n\n1. Notice\nLumen visitors sign in at reception.\n"),
    "internal": (b"Lumen Internal Guide\nVersion: 1.0\nEffective Date: 2024-01-01\n\n1. Guide\nLumen staff badge in at gate 2.\n"),
    "restricted": (b"Lumen Restricted Protocol\nVersion: 1.0\nEffective Date: 2024-01-01\n\n"
                   b"1. Protocol\nThe zircolith vault code rotates every 9 days.\n"),
}


@pytest.fixture(scope="module")
def aud(client):
    return login(client, "aud1", "aud123")


@pytest.fixture(scope="module")
def roles(emp, aud, admin):
    return {"employee": emp, "auditor": aud, "admin": admin}


@pytest.fixture(scope="module")
def lumen(client, admin):
    ids = {}
    for vis, data in DOCS.items():
        title = data.split(b"\n")[0].decode()
        r = upload(client, admin, f"lumen_{vis}.txt", data, title=title, family=title, version="1.0",
                   effective_date="2024-01-01", visibility=vis)
        assert r.status_code == 201, r.text
        ids[vis] = r.json()["id"]
    return ids


# ------------------------------------------------------------------ service
@pytest.mark.parametrize("role, expected", [
    ("employee", {"public", "internal"}),
    ("auditor", {"public", "internal", "restricted"}),
    ("admin", {"public", "internal", "restricted"}),
    ("guest", {"public"}),
    ("", {"public"}),
])
def test_allowed_visibilities_per_role(role, expected):
    assert allowed_visibilities(User(role=role)) == expected


def test_allowed_visibilities_returns_a_copy():
    user = User(role="employee")
    allowed_visibilities(user).add("restricted")
    assert not can_view(user, "restricted")


# ------------------------------------------------------------------ documents
@pytest.mark.parametrize("role, visible", [
    ("employee", {"public", "internal"}),
    ("auditor", {"public", "internal", "restricted"}),
    ("admin", {"public", "internal", "restricted"}),
])
def test_document_list_detail_chunks_per_role(client, roles, lumen, role, visible):
    headers = roles[role]
    listed = {d["id"] for d in client.get("/api/documents", headers=headers).json()["items"]}
    families = {f["family"] for f in client.get("/api/families", headers=headers).json()}
    for vis, doc_id in lumen.items():
        allowed = vis in visible
        assert (doc_id in listed) == allowed
        assert any(f.startswith("Lumen") and vis.capitalize() in f for f in families) == allowed
        for path in (f"/api/documents/{doc_id}", f"/api/documents/{doc_id}/chunks"):
            r = client.get(path, headers=headers)
            assert r.status_code == (200 if allowed else 403), (role, vis, path)
            if not allowed:
                assert SECRET_WORD not in r.text.lower()


def test_title_search_does_not_reveal_restricted_documents(client, emp, lumen):
    r = client.get("/api/documents?q=Lumen", headers=emp)
    assert lumen["restricted"] not in {d["id"] for d in r.json()["items"]}


# ------------------------------------------------------------------ indirect endpoints
def test_search_never_returns_restricted_to_employee(client, emp, aud, lumen):
    for body in ({"query": "zircolith vault code"},
                 {"query": "zircolith vault code", "doc_ids": [lumen["restricted"]], "include_superseded": True}):
        r = client.post("/api/search", json=body, headers=emp)
        assert r.status_code == 200
        assert SECRET_WORD not in r.text.lower()
        assert all(p["doc_id"] != lumen["restricted"] for p in r.json()["passages"])
    r = client.post("/api/search", json={"query": "zircolith vault code"}, headers=aud)
    assert any(p["doc_id"] == lumen["restricted"] for p in r.json()["passages"])


def test_ask_about_restricted_content(client, emp, aud, lumen):
    r = client.post("/api/ask", json={"question": "How often does the zircolith vault code rotate?",
                                      "doc_ids": [lumen["restricted"]]}, headers=emp)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "abstained" and SECRET_WORD not in r.text.lower()
    assert all(c["doc_id"] != lumen["restricted"] for c in body["citations"])
    r = client.post("/api/ask", json={"question": "How often does the zircolith vault code rotate?"}, headers=aud)
    assert any(c["doc_id"] == lumen["restricted"] for c in r.json()["citations"])


@pytest.mark.parametrize("role, status", [("employee", 403), ("auditor", 200), ("admin", 200)])
def test_compare_with_restricted_document(client, roles, lumen, role, status):
    r = client.post("/api/compare", json={"doc_a_id": lumen["internal"], "doc_b_id": lumen["restricted"]},
                    headers=roles[role])
    assert r.status_code == status
    if status == 403:
        assert SECRET_WORD not in r.text.lower()


def test_employee_may_compare_public_and_internal(client, emp, lumen):
    r = client.post("/api/compare", json={"doc_a_id": lumen["public"], "doc_b_id": lumen["internal"]}, headers=emp)
    assert r.status_code == 200


def test_reviewer_history_of_restricted_query_is_masked_for_employee(client, emp, aud, lumen):
    """An auditor's restricted query can't be opened by an employee at all."""
    qid = client.post("/api/ask", json={"question": "zircolith vault code rotation?"}, headers=aud).json()["query_id"]
    r = client.get(f"/api/queries/{qid}", headers=emp)
    assert r.status_code == 403 and SECRET_WORD not in r.text.lower()
    assert client.get(f"/api/queries/{qid}", headers=aud).status_code == 200


# ------------------------------------------------------------------ role-only endpoints
@pytest.mark.parametrize("role", ["employee", "auditor"])
def test_only_admin_changes_documents(client, roles, lumen, role):
    headers = roles[role]
    assert upload(client, headers, "nope.txt", b"1. X\nNope.\n").status_code == 403
    assert client.patch(f"/api/documents/{lumen['public']}", json={"status": "superseded"}, headers=headers).status_code == 403
    assert client.delete(f"/api/documents/{lumen['public']}", headers=headers).status_code == 403


@pytest.mark.parametrize("role, status", [("employee", 403), ("auditor", 200), ("admin", 200)])
def test_query_history_roles(client, roles, role, status):
    assert client.get("/api/queries", headers=roles[role]).status_code == status


@pytest.mark.parametrize("path, method", [
    ("/api/documents", "get"), ("/api/families", "get"), ("/api/queries", "get"),
    ("/api/search", "post"), ("/api/ask", "post"), ("/api/compare", "post"),
])
def test_everything_requires_a_token(client, path, method):
    r = getattr(client, method)(path, **({"json": {}} if method == "post" else {}))
    assert r.status_code == 401
