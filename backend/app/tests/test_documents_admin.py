"""S8: PATCH / DELETE documents (admin) and the effect on search. Owner: Gayathri (Member 2 – Document Processing & Ingestion)."""
from app.tests.test_ingest import upload

DOC = b"Parking Rules\nVersion: 1.0\nEffective Date: 2025-01-01\n\n1. Spaces\nFlarnpark spaces are assigned monthly.\n"


def test_patch_and_delete(client, admin, emp):
    r = upload(client, admin, "parking.txt", DOC, title="Parking Rules", family="Parking Rules")
    assert r.status_code == 201
    doc_id = r.json()["id"]

    r = client.patch(f"/api/documents/{doc_id}", json={"visibility": "restricted"}, headers=admin)
    assert r.status_code == 200 and r.json()["visibility"] == "restricted"
    hits = client.post("/api/search", json={"query": "flarnpark spaces"}, headers=emp).json()["passages"]
    assert all(p["doc_id"] != doc_id for p in hits)  # access change applies to search immediately

    assert client.patch(f"/api/documents/{doc_id}", json={}, headers=admin).status_code == 422
    assert client.patch(f"/api/documents/{doc_id}", json={"status": "bogus"}, headers=admin).status_code == 422

    assert client.delete(f"/api/documents/{doc_id}", headers=admin).status_code == 204
    assert client.get(f"/api/documents/{doc_id}", headers=admin).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}", headers=admin).status_code == 404
    hits = client.post("/api/search", json={"query": "flarnpark spaces"}, headers=admin).json()["passages"]
    assert all(p["doc_id"] != doc_id for p in hits)
