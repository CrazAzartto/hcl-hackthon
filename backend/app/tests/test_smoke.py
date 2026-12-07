"""S0 smoke tests: app boots, auth works, error shape is uniform, /ask runs end to end. Owner: Monika (Member 1 – Backend & System Integration)."""


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["db"] == "ok" and body["llm"] == "disabled"


def test_login_bad_password_is_401_with_error_shape(client):
    r = client.post("/api/auth/login", json={"username": "emp1", "password": "nope"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_missing_token_is_401(client):
    assert client.get("/api/documents").status_code == 401


def test_validation_error_shape(client, emp):
    r = client.post("/api/ask", json={"question": ""}, headers=emp)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_employee_cannot_see_metrics(client, emp):
    assert client.get("/api/metrics", headers=emp).status_code == 403


def test_documents_list(client, emp):
    r = client.get("/api/documents", headers=emp)
    assert r.status_code == 200 and isinstance(r.json()["items"], list)


def test_ask_end_to_end(client, emp):
    r = client.post("/api/ask", json={"question": "When must travel claims be submitted?"}, headers=emp)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] in {"answered", "answered_with_conflict", "abstained"}
    assert body["disclaimer"]
