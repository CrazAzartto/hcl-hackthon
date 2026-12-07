"""Ingestion edge cases: file checks, unreadable files, encodings, page numbers and Word tables.

Each test uploads its own small file with unique text, so the duplicate check (SHA-256)
never interferes between tests. Every document uses its own family, so no test
supersedes another test's document.
"""
import io

from docx import Document as DocxDocument
from fpdf import FPDF
from pypdf import PdfWriter

from app.config import settings
from app.services.parsers import parse_docx
from app.services.sections import detect_sections

HEADER = "Version: 1.0\nEffective Date: 2025-01-01\n"


def upload(client, headers, name, data, family):
    fields = {"title": family, "family": family, "status": "approved", "visibility": "internal"}
    return client.post("/api/documents", files={"file": (name, data)}, data=fields, headers=headers)


def error_code(response):
    return response.json()["error"]["code"]


def make_pdf(pages: list[str]) -> bytes:
    """A real PDF with a text layer: one string per page, lines split on newlines."""
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    for text in pages:
        pdf.add_page()
        for line in text.split("\n"):
            pdf.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def make_docx_with_table() -> bytes:
    """Word file where the table sits inside section 1, before section 2 starts."""
    d = DocxDocument()
    d.add_paragraph("Version: 1.0")
    d.add_paragraph("Effective Date: 2025-01-01")
    d.add_heading("1. Approval Limits", 1)
    d.add_paragraph("Purchases need approval according to this table.")
    table = d.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Amount", "Approver"
    table.cell(1, 0).text, table.cell(1, 1).text = "Up to INR 50,000", "Line manager"
    d.add_heading("2. Records", 1)
    d.add_paragraph("Keep every receipt for seven years.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


# ---------- File checks: rejected before any parsing (422 VALIDATION_ERROR) ----------

def test_oversized_file_rejected(client, admin):
    too_big = b"%PDF" + b"0" * (settings.max_upload_mb * 1024 * 1024)
    r = upload(client, admin, "huge.pdf", too_big, "Huge")
    assert r.status_code == 422 and error_code(r) == "VALIDATION_ERROR"
    assert "larger than" in r.json()["error"]["message"]


def test_pdf_renamed_as_docx_rejected(client, admin):
    """Magic bytes catch a file whose name doesn't match its content."""
    r = upload(client, admin, "policy.docx", make_pdf(["1. Scope\nRenamed file."]), "Renamed")
    assert r.status_code == 422 and error_code(r) == "VALIDATION_ERROR"


def test_txt_with_binary_content_rejected(client, admin):
    r = upload(client, admin, "notes.txt", b"1. Scope\x00\x01\x02 hidden binary", "Binary")
    assert r.status_code == 422 and error_code(r) == "VALIDATION_ERROR"


# ---------- Unreadable files: valid type, but no usable text (422 UNPROCESSABLE_DOCUMENT) ----------

def test_scanned_pdf_without_text_rejected(client, admin):
    """A scanned PDF is a real PDF with no text layer; we can't read it without OCR."""
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    r = upload(client, admin, "scanned.pdf", buf.getvalue(), "Scanned")
    assert r.status_code == 422 and error_code(r) == "UNPROCESSABLE_DOCUMENT"
    assert "OCR" in r.json()["error"]["message"]


def test_corrupt_pdf_with_valid_header_rejected(client, admin):
    r = upload(client, admin, "corrupt.pdf", b"%PDF-1.7\nthis is not really a pdf body", "Corrupt")
    assert r.status_code == 422 and error_code(r) == "UNPROCESSABLE_DOCUMENT"


# ---------- Files that must be accepted ----------

def test_uppercase_extension_accepted(client, admin):
    r = upload(client, admin, "POLICY.PDF", make_pdf([HEADER + "1. Scope\nUppercase name works."]), "Upper")
    assert r.status_code == 201, r.text
    assert r.json()["file_type"] == "pdf"


def test_windows_encoded_txt_keeps_accents(client, admin):
    """A TXT saved by old Windows tools (not UTF-8) is still read, accents intact."""
    data = (HEADER + "1. Café Rules\nThe café near the office is approved for meetings.\n").encode("cp1252")
    r = upload(client, admin, "cafe.txt", data, "Cafe")
    assert r.status_code == 201, r.text
    chunks = client.get(f"/api/documents/{r.json()['id']}/chunks", headers=admin).json()["items"]
    assert any("café near the office" in c["text"] for c in chunks)


def test_pdf_sections_keep_their_page_numbers(client, admin):
    pdf = make_pdf([HEADER + "1. Booking\nBook through the travel portal.",
                    "2. Claims\nSubmit claims within 15 days."])
    r = upload(client, admin, "paged.pdf", pdf, "Paged")
    assert r.status_code == 201, r.text
    assert r.json()["page_count"] == 2
    chunks = client.get(f"/api/documents/{r.json()['id']}/chunks", headers=admin).json()["items"]
    claims = next(c for c in chunks if c["section"] == "2. Claims")
    assert (claims["page_start"], claims["page_end"]) == (2, 2)


# ---------- Word tables stay in the section where they appear ----------

def test_docx_table_rows_keep_document_order():
    texts = [line.text for line in parse_docx(make_docx_with_table())]
    assert texts.index("Up to INR 50,000 | Line manager") < texts.index("2. Records")


def test_docx_table_belongs_to_its_section(client, admin):
    sections = {s.section: s.text for s in detect_sections(parse_docx(make_docx_with_table()))}
    assert "Line manager" in sections["1. Approval Limits"]
    assert "Line manager" not in sections["2. Records"]

    r = upload(client, admin, "limits.docx", make_docx_with_table(), "Limits")
    assert r.status_code == 201, r.text
    chunks = client.get(f"/api/documents/{r.json()['id']}/chunks", headers=admin).json()["items"]
    limits = next(c for c in chunks if c["section"] == "1. Approval Limits")
    assert "Up to INR 50,000 | Line manager" in limits["text"]
