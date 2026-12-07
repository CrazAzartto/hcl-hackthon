"""Clause comparison (FR-05, ARCHITECTURE §6.11, §7.4). Owner: Nisarg (Member 4 – Version Management & Compliance).

Unit tests build Clause objects directly (alignment, diff, overlap, summary); API tests upload
small TXT policies through the real ingestion pipeline and call POST /api/compare.
"""
import re
from datetime import date

import numpy as np
import pytest

from app.models import Document
from app.services import compare, embeddings
from app.services.chunker import split_text
from app.services.compare import Clause, merge_chunk_texts
from app.tests.conftest import login
from app.tests.test_ingest import upload


# ================================================================== unit helpers
def clause(i: int, label: str, text: str, chunk_ids: list[int] | None = None, starts: list[int] | None = None) -> Clause:
    m = re.match(r"\s*(\d+(?:\.\d+)*)", label)
    c = Clause(index=i, label=label, number=m.group(1) if m else None, heading=compare._heading(label),
               text=" ".join(text.split()), chunk_ids=chunk_ids or [100 + i], chunk_starts=starts or [0])
    c.tokens = compare._TOKEN_RE.findall(c.text)
    return c


def rows_of(a: list[Clause], b: list[Clause]):
    return compare._rows(a, b)


def side_text(diff: list[dict], side: str) -> str:
    keep = {"equal", "delete" if side == "a" else "insert"}
    return "".join(d["text"] for d in diff if d["op"] in keep)


# ================================================================== same / modified / added / removed
def test_identical_clause_is_same_with_full_similarity():
    a = [clause(0, "1. Purpose", "This policy explains leave.")]
    b = [clause(0, "1. Purpose", "This policy explains leave.")]
    (row,) = rows_of(a, b)
    assert row.change == "same" and row.similarity == 1.0
    assert row.diff == [{"op": "equal", "text": "This policy explains leave."}]


def test_number_change_is_modified_with_word_diff():
    a = [clause(0, "2. Allowance", "Employees receive 20 days of leave per year.")]
    b = [clause(0, "2. Allowance", "Employees receive 25 days of leave per year.")]
    (row,) = rows_of(a, b)
    assert row.change == "modified"
    assert 0 < row.similarity < 1
    assert {"op": "delete", "text": "20 "} in row.diff and {"op": "insert", "text": "25 "} in row.diff
    # the diff rebuilds both texts exactly
    assert side_text(row.diff, "a") == a[0].text and side_text(row.diff, "b") == b[0].text


def test_cosmetic_edit_in_long_clause_counts_as_same():
    base = " ".join(f"word{i}" for i in range(80)).replace("0", "o")  # long clause without digits
    a = [clause(0, "3. Rules", base + " Leave must be approved.")]
    b = [clause(0, "3. Rules", base + " leave must be approved.")]  # only capitalisation
    (row,) = rows_of(a, b)
    assert row.similarity > compare.SAME_RATIO and row.change == "same"


def test_tiny_number_change_in_long_clause_is_never_hidden():
    base = " ".join(f"word{i}" for i in range(80)).replace("0", "o")
    a = [clause(0, "3. Rules", base + " Claims within 30 days.")]
    b = [clause(0, "3. Rules", base + " Claims within 15 days.")]
    (row,) = rows_of(a, b)
    assert row.similarity > compare.SAME_RATIO
    assert row.change == "modified"


def test_added_and_removed_clauses():
    a = [clause(0, "1. Purpose", "Purpose text."), clause(1, "2. Old Rule", "Requests are sent by fax machine only.")]
    b = [clause(0, "1. Purpose", "Purpose text."), clause(1, "3. Public Holidays", "Eleven public holidays apply nationwide.")]
    rows = rows_of(a, b)
    changes = {(r.change, r.a.label if r.a else None, r.b.label if r.b else None) for r in rows}
    assert ("removed", "2. Old Rule", None) in changes
    assert ("added", None, "3. Public Holidays") in changes
    for r in rows:
        if r.change in ("added", "removed"):
            assert r.similarity == 0.0
    removed = next(r for r in rows if r.change == "removed")
    assert removed.chunk_a == 101 and removed.chunk_b is None and removed.diff[0]["op"] == "delete"


# ================================================================== alignment
def test_alignment_by_heading_when_sections_are_renumbered():
    a = [clause(0, "1. Purpose", "Purpose text."), clause(1, "2. Carry Over", "Up to 5 days carry over.")]
    b = [clause(0, "1. Purpose", "Purpose text."), clause(1, "2. Sick Leave", "Sick leave needs a certificate."),
         clause(2, "3. Carry Over", "Up to 5 days carry over.")]
    rows = rows_of(a, b)
    carry = next(r for r in rows if r.b and r.b.label == "3. Carry Over")
    assert carry.a.label == "2. Carry Over" and carry.change == "same"
    sick = next(r for r in rows if r.b and r.b.label == "2. Sick Leave")
    assert sick.change == "added"


def test_alignment_by_number_when_heading_is_renamed():
    a = [clause(0, "3. Carry Over", "Up to 5 days may be carried over to the next year.")]
    b = [clause(0, "3. Carryover Rules", "Up to 5 days may be carried over to the next calendar year.")]
    (row,) = rows_of(a, b)
    assert row.a and row.b and row.change == "modified"


def test_same_number_but_unrelated_text_is_not_forced_together():
    a = [clause(0, "4. Meals", "Dinner is reimbursed up to the daily limit set by finance.")]
    b = [clause(0, "4. Security", "Badges must be worn visibly at all times on site.")]
    rows = rows_of(a, b)
    assert sorted(r.change for r in rows) == ["added", "removed"]


def test_alignment_by_content_similarity_without_numbers_or_headings():
    text = "Employees may work remotely two days per week with manager approval and a secure connection."
    a = [clause(0, "Introduction", text)]
    b = [clause(0, "Overview", text.replace("two", "three"))]
    (row,) = rows_of(a, b)
    assert row.a and row.b and row.change == "modified"


def test_duplicate_headings_fall_back_to_content():
    a = [clause(0, "General", "Alpha rules about parking cars on site."), clause(1, "General", "Beta rules about visitors.")]
    b = [clause(0, "General", "Beta rules about visitors."), clause(1, "General", "Alpha rules about parking cars on site.")]
    rows = rows_of(a, b)
    assert all(r.change == "same" for r in rows)
    assert {(r.a.index, r.b.index) for r in rows} == {(0, 1), (1, 0)}


def test_embedding_similarity_used_when_available(monkeypatch):
    a = [clause(0, "Gifts", "Presents from vendors must be declared.")]
    b = [clause(0, "Hospitality", "Supplier hospitality has to be registered.")]  # low word overlap
    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "encode", lambda texts: np.ones((len(texts), 4), np.float32))  # cosine 1.0
    (row,) = rows_of(a, b)
    assert row.a and row.b


def test_zero_embeddings_are_not_read_as_similar(monkeypatch):
    a = [clause(0, "Gifts", "Presents from vendors must be declared.")]
    b = [clause(0, "Hospitality", "Supplier hospitality has to be registered.")]
    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "encode", lambda texts: np.zeros((len(texts), 4), np.float32))
    assert sorted(r.change for r in rows_of(a, b)) == ["added", "removed"]


def test_row_order_follows_document_b_with_removed_rows_in_place():
    a = [clause(0, "1. One", "One."), clause(1, "2. Two", "Two only in A."), clause(2, "3. Three", "Three.")]
    b = [clause(0, "1. One", "One."), clause(1, "3. Three", "Three."), clause(2, "4. Four", "Four only in B.")]
    labels = [(r.a.label if r.a else None, r.b.label if r.b else None) for r in rows_of(a, b)]
    assert labels == [("1. One", "1. One"), ("2. Two", None), ("3. Three", "3. Three"), (None, "4. Four")]


# ================================================================== overlapping chunks + chunk references
def test_merge_removes_chunker_overlap():
    first = "Sentence one is here. Sentence two is here. Sentence three is the overlap."
    second = "Sentence three is the overlap. Sentence four is new."
    text, starts = merge_chunk_texts([first, second])
    assert text == "Sentence one is here. Sentence two is here. Sentence three is the overlap. Sentence four is new."
    assert text.count("Sentence three") == 1
    assert starts == [0, len(first) + 1]


def test_merge_keeps_text_without_overlap_and_short_coincidences():
    text, _ = merge_chunk_texts(["Ends with the end.", "the end. Starts again."])  # 8-char match < 20
    assert text == "Ends with the end. the end. Starts again."
    text, _ = merge_chunk_texts(["First  part\nwith   spaces.", "Second part."])
    assert text == "First part with spaces. Second part."


def test_merge_undoes_the_real_chunker_overlap():
    sentences = [f"Clause sentence number {i} explains a separate rule in detail." for i in range(40)]
    original = " ".join(sentences)
    pieces = split_text(original)  # the team's chunker (900 chars, 150-char sentence overlap)
    assert len(pieces) > 2 and sum(len(p) for p in pieces) > len(original)  # overlap really exists
    merged, _ = merge_chunk_texts(pieces)
    assert merged == original


def test_overlapping_chunks_do_not_create_diff_noise():
    sentences = [f"Rule {chr(65 + i % 26)}{i} applies to every site and every contractor team." for i in range(30)]
    original = " ".join(sentences)
    pieces = split_text(original)
    starts = merge_chunk_texts(pieces)[1]
    a = [clause(0, "5. Site Rules", original)]  # stored as one chunk
    b = [clause(0, "5. Site Rules", merge_chunk_texts(pieces)[0], chunk_ids=list(range(200, 200 + len(pieces))),
                starts=starts)]
    (row,) = rows_of(a, b)
    assert row.change == "same" and row.similarity == 1.0


def test_chunk_reference_points_at_the_chunk_with_the_first_change():
    a_text, a_starts = merge_chunk_texts(["Part one stays the same here.", "Claims within 30 days."])
    b_text, b_starts = merge_chunk_texts(["Part one stays the same here.", "Claims within 15 days."])
    a = [clause(0, "4. Claims", a_text, chunk_ids=[11, 12], starts=a_starts)]
    b = [clause(0, "4. Claims", b_text, chunk_ids=[21, 22], starts=b_starts)]
    (row,) = rows_of(a, b)
    assert (row.chunk_a, row.chunk_b) == (12, 22)


# ================================================================== summary + audit record
def doc(i, title, family, version, eff, status="approved"):
    return Document(id=i, title=title, family=family, version=version, effective_date=eff, status=status,
                    visibility="internal", file_name="x", stored_name="x", file_type="txt", file_sha256=str(i))


def test_summary_version_comparison_with_number_change_first():
    a = [clause(0, "1. Purpose", "Explains travel."), clause(1, "4. Claims", "Claims within 30 days of travel.")]
    b = [clause(0, "1. Purpose", "Explains business travel."), clause(1, "4. Claims", "Claims within 15 days of travel.")]
    rows = rows_of(a, b)
    old = doc(1, "Travel Policy", "Travel Policy", "1.0", date(2023, 1, 1), "superseded")
    new = doc(2, "Travel Policy", "Travel Policy", "2.0", date(2025, 4, 1))
    text = compare._summary(old, new, rows, None, date(2026, 6, 1))
    assert text.startswith("Version comparison (Travel Policy): A = Travel Policy v1.0, effective 2023-01-01")
    assert "A is a superseded version" in text
    assert "2 modified, 0 added, 0 removed, 0 unchanged" in text
    assert text.index("'30' → '15' [A2][B2]") < text.index("1. Purpose")


def test_summary_flags_cross_document_future_unknown_and_draft():
    a = doc(1, "Travel Policy", "Travel Policy", "2.0", date(2025, 4, 1))
    b = doc(2, "Expense SOP", "Expense SOP", None, None, "unknown")
    text = compare._summary(a, b, [], None, date(2026, 6, 1))
    assert "Cross-document comparison" in text and "B has an unknown version or effective date" in text
    future = doc(3, "Leave Policy", "Leave Policy", "4.0", date(2027, 1, 1))
    current = doc(4, "Leave Policy", "Leave Policy", "3.0", date(2025, 1, 1))
    text = compare._summary(future, current, [], None, date(2026, 6, 1))
    assert "A is not in force until 2027-01-01" in text and "A is the newer version" in text
    draft = doc(5, "Leave Policy", "Leave Policy", "5.0", date(2025, 6, 1), "draft")
    assert "B is a draft" in compare._summary(current, draft, [], None, date(2026, 6, 1))


def test_summary_when_topic_matches_nothing():
    a = doc(1, "Travel Policy", "Travel Policy", "1.0", date(2023, 1, 1))
    b = doc(2, "Travel Policy", "Travel Policy", "2.0", date(2025, 1, 1))
    assert 'No section of either document matches the topic "submarines".' in compare._summary(a, b, [], "submarines", date(2026, 1, 1))


def test_audit_record_logs_chunk_ids_and_short_fragments_only():
    long_text = "Claims within 30 days. " + "Extra words. " * 50
    a = [clause(0, "4. Claims", long_text, chunk_ids=[11])]
    b = [clause(0, "4. Claims", long_text.replace("30", "15"), chunk_ids=[21]), clause(1, "5. New", "Brand new rule.", chunk_ids=[22])]
    rows = rows_of(a, b)
    result = {"rows": [compare._row_out(r) for r in rows], "summary": "S", "summary_mode": "rule"}
    passages, record = compare.audit_record(result)
    assert [p["chunk_id"] for p in passages] == [11, 21, 22]
    assert [c["marker"] for c in record["citations"]] == ["A1", "B1", "B2"]
    assert all(len(c["quote"]) <= compare.FRAGMENT_MAX for c in record["citations"])
    assert record["summary"] == "S" and record["version_notes"] == []


# ================================================================== API
V1 = (b"Zephyr Leave Policy\nVersion: 1.0\nEffective Date: 2023-01-01\n\n"
      b"1. Purpose\nThis policy explains how zephyr leave works for all staff.\n\n"
      b"2. Annual Allowance\nEmployees receive 20 days of zephyr leave per year.\n\n"
      b"3. Carry Over\nUp to 5 days of zephyr leave may be carried over to the next year.\n\n"
      b"4. Fax Requests\nZephyr leave requests are sent by fax to the personnel office.\n")
V2 = (b"Zephyr Leave Policy\nVersion: 2.0\nEffective Date: 2025-01-01\n\n"
      b"1. Purpose\nThis policy explains how zephyr leave works for all staff.\n\n"
      b"2. Annual Allowance\nEmployees receive 25 days of zephyr leave per year.\n\n"
      b"3. Carry Over\nUp to 5 days of zephyr leave may be carried over to the next year.\n\n"
      b"5. Public Holidays\nEleven quasar holidays are observed at every site.\n")
OTHER = (b"Nimbus Travel Guide\nVersion: 1.0\nEffective Date: 2024-01-01\n\n"
         b"1. Purpose\nThis guide explains nimbus travel booking.\n\n2. Booking\nBook nimbus trips 14 days ahead.\n")
SECRET = (b"Obsidian Investigation Procedure\nVersion: 1.0\nEffective Date: 2024-01-01\n\n"
          b"1. Purpose\nObsidian investigations are confidential.\n\n2. Interviews\nObsidian interviews happen within 3 days.\n")


@pytest.fixture(scope="module")
def aud(client):
    return login(client, "aud1", "aud123")


@pytest.fixture(scope="module")
def docs(client, admin):
    ids = {}
    for key, name, data, family, version, eff, vis in [
        ("v1", "zephyr_v1.txt", V1, "Zephyr Leave Policy", "1.0", "2023-01-01", "internal"),
        ("v2", "zephyr_v2.txt", V2, "Zephyr Leave Policy", "2.0", "2025-01-01", "internal"),
        ("other", "nimbus.txt", OTHER, "Nimbus Travel Guide", "1.0", "2024-01-01", "public"),
        ("secret", "obsidian.txt", SECRET, "Obsidian Investigation Procedure", "1.0", "2024-01-01", "restricted"),
    ]:
        r = upload(client, admin, name, data, title=family, family=family, version=version,
                   effective_date=eff, visibility=vis)
        assert r.status_code == 201, r.text
        ids[key] = r.json()["id"]
    return ids


def post(client, headers, a, b, topic=None):
    return client.post("/api/compare", json={"doc_a_id": a, "doc_b_id": b, "topic": topic}, headers=headers)


def test_api_version_comparison(client, emp, docs):
    r = post(client, emp, docs["v1"], docs["v2"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["doc_a"] == {"id": docs["v1"], "title": "Zephyr Leave Policy", "version": "1.0"}
    by_section = {(row["section_a"], row["section_b"]): row for row in body["rows"]}
    allowance = by_section[("2. Annual Allowance", "2. Annual Allowance")]
    assert allowance["change"] == "modified" and allowance["chunk_a"] and allowance["chunk_b"]
    assert {"op": "delete", "text": "20 "} in allowance["diff"] and {"op": "insert", "text": "25 "} in allowance["diff"]
    assert by_section[("1. Purpose", "1. Purpose")]["change"] == "same"
    assert by_section[("4. Fax Requests", None)]["change"] == "removed"
    assert by_section[(None, "5. Public Holidays")]["change"] == "added"
    # the older version was superseded by the upload of v2 — it is still compared, and flagged
    assert "A is a superseded version" in body["summary"]
    assert "'20' → '25'" in body["summary"] and body["summary_mode"] == "rule"


def test_api_comparison_is_audited(client, emp, docs):
    from app.db import SessionLocal
    from app.models import Citation, Query, QueryPassage

    body = post(client, emp, docs["v1"], docs["v2"], topic="annual allowance").json()
    assert body["query_id"] > 0
    with SessionLocal() as db:
        q = db.get(Query, body["query_id"])
        assert q.kind == "compare" and q.status == "answered" and q.answer_mode == "extractive"
        assert q.answer_text == body["summary"] and q.latency_ms is not None
        assert q.question == f'Compare document {docs["v1"]} with document {docs["v2"]} on "annual allowance"'
        logged = {p.chunk_id for p in db.query(QueryPassage).filter_by(query_id=q.id)}
        expected = {row[k] for row in body["rows"] for k in ("chunk_a", "chunk_b") if row[k]}
        assert logged == expected
        assert db.query(Citation).filter_by(query_id=q.id).count() == sum(
            1 for row in body["rows"] for k in ("chunk_a", "chunk_b") if row[k])


def test_api_topic_filter(client, emp, docs):
    body = post(client, emp, docs["v1"], docs["v2"], topic="carry over").json()
    assert [(r["section_a"], r["section_b"]) for r in body["rows"]] == [("3. Carry Over", "3. Carry Over")]
    assert 'on "carry over"' in body["summary"]


def test_api_topic_without_match(client, emp, docs):
    body = post(client, emp, docs["v1"], docs["v2"], topic="submarine periscope").json()
    assert body["rows"] == [] and "No section of either document matches" in body["summary"]


def test_api_cross_document(client, emp, docs):
    body = post(client, emp, docs["v2"], docs["other"]).json()
    assert "Cross-document comparison" in body["summary"]


def test_api_same_document_rejected(client, emp, docs):
    r = post(client, emp, docs["v2"], docs["v2"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_api_missing_document(client, emp, docs):
    r = post(client, emp, docs["v2"], 999_999)
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_api_restricted_document_forbidden_for_employee_and_not_logged(client, emp, docs):
    from app.db import SessionLocal
    from app.models import Query

    with SessionLocal() as db:
        before = db.query(Query).count()
    for a, b in ((docs["v2"], docs["secret"]), (docs["secret"], docs["v2"])):
        r = post(client, emp, a, b)
        assert r.status_code == 403 and "obsidian" not in r.text.lower()
    with SessionLocal() as db:
        assert db.query(Query).count() == before


def test_api_auditor_and_admin_may_compare_restricted(client, aud, admin, docs):
    for headers in (aud, admin):
        r = post(client, headers, docs["other"], docs["secret"])
        assert r.status_code == 200, r.text


def test_api_requires_login(client, docs):
    assert client.post("/api/compare", json={"doc_a_id": docs["v1"], "doc_b_id": docs["v2"]}).status_code == 401


def test_api_validation_error_for_bad_body(client, emp):
    r = client.post("/api/compare", json={"doc_a_id": "abc"}, headers=emp)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_history_hides_comparison_when_document_becomes_restricted(client, emp, admin, docs):
    """Audit privacy: the asker's own comparison is masked once a document is no longer visible to them."""
    extra = (b"Quill Expense Rules\nVersion: 1.0\nEffective Date: 2024-01-01\n\n"
             b"1. Limits\nQuill dinners are capped at 40 euros per person.\n")
    r = upload(client, admin, "quill.txt", extra, title="Quill Expense Rules", family="Quill Expense Rules",
               version="1.0", effective_date="2024-01-01", visibility="internal")
    assert r.status_code == 201, r.text
    quill = r.json()["id"]
    query_id = post(client, emp, docs["other"], quill).json()["query_id"]
    assert client.get(f"/api/queries/{query_id}", headers=emp).json()["answer"]

    assert client.patch(f"/api/documents/{quill}", json={"visibility": "restricted"}, headers=admin).status_code == 200
    detail = client.get(f"/api/queries/{query_id}", headers=emp)
    assert detail.status_code == 200
    assert "quill" not in detail.text.lower()
    assert detail.json()["answer"].startswith("[answer hidden")
