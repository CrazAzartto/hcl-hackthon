"""Upload API: happy path, duplicate 409, bad files 422, role 403, supersede rule, unknown version. Owner: Gayathri (Member 2 – Document Processing & Ingestion)."""
import io

from docx import Document as DocxDocument

TXT_V1 = b"Gift Rules\nVersion: 1.0\nEffective Date: 2024-01-01\n\n1. Limits\nGifts up to INR 1,000 are allowed.\n"
TXT_V2 = b"Gift Rules\nVersion: 2.0\nEffective Date: 2025-01-01\n\n1. Limits\nGifts up to INR 2,500 are allowed.\n"


def upload(client, headers, name, data, **form):
    fields = {"title": "Gift Rules", "family": "Gift Rules", "status": "approved", "visibility": "internal", **form}
    return client.post("/api/documents", files={"file": (name, data)}, data=fields, headers=headers)


def test_employee_cannot_upload(client, emp):
    assert upload(client, emp, "g.txt", TXT_V1).status_code == 403


def test_upload_txt_then_duplicate_then_supersede(client, admin):
    r1 = upload(client, admin, "gifts_v1.txt", TXT_V1)
    assert r1.status_code == 201, r1.text
    v1 = r1.json()
    assert v1["version"] == "1.0" and v1["effective_date"] == "2024-01-01"  # read from the text
    assert v1["sections"][-1] == "1. Limits" and v1["chunk_count"] >= 1

    dup = upload(client, admin, "copy.txt", TXT_V1)
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "CONFLICT"

    r2 = upload(client, admin, "gifts_v2.txt", TXT_V2)
    assert r2.status_code == 201
    assert r2.json()["superseded_doc_ids"] == [v1["id"]]
    assert client.get(f"/api/documents/{v1['id']}", headers=admin).json()["status"] == "superseded"


def test_future_version_supersedes_nothing(client, admin):
    future = TXT_V2.replace(b"2.0", b"3.0").replace(b"2025-01-01", b"2099-01-01").replace(b"2,500", b"9,999")
    r = upload(client, admin, "gifts_v3.txt", future)
    assert r.status_code == 201 and r.json()["superseded_doc_ids"] == []


def test_missing_version_becomes_unknown(client, admin):
    r = upload(client, admin, "notes.txt", b"1. Notes\nSome guidance without a version.\n", title="Notes", family="Notes")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "unknown" and body["ingest_warnings"]


def test_docx_headings(client, admin):
    d = DocxDocument()
    d.add_heading("Leave Rules", 0)
    d.add_paragraph("Version: 1.0")
    d.add_paragraph("Effective Date: 2025-01-01")
    d.add_heading("2. Annual Leave", 1)
    d.add_paragraph("Employees earn 24 days of leave.")
    buf = io.BytesIO()
    d.save(buf)
    r = upload(client, admin, "leave.docx", buf.getvalue(), title="Leave Rules", family="Leave Rules")
    assert r.status_code == 201, r.text
    assert "2. Annual Leave" in r.json()["sections"]


def test_bad_files_rejected(client, admin):
    assert upload(client, admin, "x.xlsx", b"PK\x03\x04abc").json()["error"]["code"] == "VALIDATION_ERROR"
    assert upload(client, admin, "fake.pdf", b"hello").status_code == 422
    assert upload(client, admin, "empty.txt", b"").status_code == 422
    r = upload(client, admin, "blank.txt", b"   \n\n")
    assert r.status_code == 422 and r.json()["error"]["code"] == "UNPROCESSABLE_DOCUMENT"
    truncated = upload(client, admin, "broken.docx", b"PK\x03\x04" + b"\x00" * 50)
    assert truncated.status_code == 422 and truncated.json()["error"]["code"] == "UNPROCESSABLE_DOCUMENT"
