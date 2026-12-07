"""compare service (§7.4): real Travel Policy v1.0 vs v2.0, plus synthetic sections for added/removed."""
import pytest

from app.db import SessionLocal
from app.models import Document, User
from app.services import compare as compare_service
from app.tests.test_ask_api import ensure_corpus


@pytest.fixture(scope="module")
def corpus(client, admin):
    ensure_corpus(client, admin)


def _doc_id(db, title: str, version: str | None) -> int:
    return db.query(Document).filter_by(title=title, version=version).one().id


def _user(db, username: str) -> User:
    return db.query(User).filter_by(username=username).one()


def _section(number: str, title: str, text: str, chunk_id: int) -> dict:
    return {"section": f"{number}. {title}", "section_number": number, "page_start": 1, "page_end": 1,
            "text": text, "chunk_ids": [chunk_id]}


# ---------- pure helpers ----------
def test_word_diff_reproduces_both_texts():
    a = "Claims must be submitted within 30 days of trip completion."
    b = "Claims must be submitted within 15 days of trip completion. Form TR-2 is required."
    diff = compare_service.word_diff(a, b)
    assert "".join(d["text"] for d in diff if d["op"] != "insert") == a
    assert "".join(d["text"] for d in diff if d["op"] != "delete") == b
    assert {"op": "delete", "text": "30"} in diff and {"op": "insert", "text": "15"} in diff


def test_rule_summary_mentions_numbers_and_added_sections():
    rows = compare_service.build_rows(
        [_section("4", "Claims", "Submit within 30 days.", 1)],
        [_section("4", "Claims Submission", "Submit within 15 days.", 2), _section("8", "Advances", "New.", 3)],
    )
    summary = compare_service.rule_summary(rows)
    assert "§4 Claims → §4 Claims Submission modified: '30' → '15'" in summary
    assert "§8 Advances added" in summary


def test_same_number_unrelated_sections_are_not_paired():
    rows = compare_service.build_rows(
        [_section("2", "Scope", "This policy applies to all permanent employees and contractors.", 1)],
        [_section("2", "Annual Leave", "Full-time staff earn 24 days of paid annual leave per year.", 2)],
    )
    assert sorted(r["change"] for r in rows) == ["added", "removed"]


def test_validate_summary_drops_uncited_and_unknown_markers():
    labels = {"A1": "within 30 days", "B1": "within 15 days"}
    reply = ("The deadline changed from 30 to 15 days [A1][B1]. Nothing else changed. "
             "A new rule was added [B9]. The limit is 99 days [B1].")
    assert compare_service.validate_summary(reply, labels) == "The deadline changed from 30 to 15 days [A1][B1]."


# ---------- real corpus ----------
def test_travel_v1_vs_v2_claims_modified(client, corpus):
    with SessionLocal() as db:
        v1, v2 = _doc_id(db, "Travel Policy", "1.0"), _doc_id(db, "Travel Policy", "2.0")
        result = compare_service.compare(db, _user(db, "admin"), v1, v2, None)

    assert result["doc_a"]["version"] == "1.0" and result["doc_b"]["version"] == "2.0"
    claims = next(r for r in result["rows"] if (r["section_a"] or "").startswith("4"))
    assert claims["change"] == "modified" and claims["section_b"].startswith("4")
    assert {"op": "delete", "text": "30"} in claims["diff"]
    assert {"op": "insert", "text": "15"} in claims["diff"]
    assert claims["chunk_a"] and claims["chunk_b"] and 0 < claims["similarity"] < 1
    added = [r for r in result["rows"] if r["change"] == "added"]
    assert any("Travel Advances" in (r["section_b"] or "") for r in added)
    assert result["summary_mode"] == "rule"  # no GROQ key in tests
    assert "'30' → '15'" in result["summary"]
    assert "_chunks" not in claims


def test_rows_follow_document_order(client, corpus):
    with SessionLocal() as db:
        v1, v2 = _doc_id(db, "Travel Policy", "1.0"), _doc_id(db, "Travel Policy", "2.0")
        rows = compare_service.compare(db, _user(db, "admin"), v1, v2, None)["rows"]
    numbers = [int((r["section_b"] or r["section_a"]).split(".")[0]) for r in rows
               if (r["section_b"] or r["section_a"])[0].isdigit()]
    assert numbers == sorted(numbers)


def test_same_document_family_pair_is_all_same(client, corpus):
    with SessionLocal() as db:
        v2 = _doc_id(db, "Travel Policy", "2.0")
        result = compare_service.compare(db, _user(db, "admin"), v2, v2, None)
    assert result["rows"] and all(r["change"] == "same" and r["similarity"] == 1.0 for r in result["rows"])
    assert result["summary"].startswith("No differences found")


def test_topic_keeps_only_matching_rows(client, corpus):
    with SessionLocal() as db:
        v1, v2 = _doc_id(db, "Travel Policy", "1.0"), _doc_id(db, "Travel Policy", "2.0")
        result = compare_service.compare(db, _user(db, "admin"), v1, v2, "claim submission deadline")
    assert result["rows"]
    assert any((r["section_a"] or "").startswith("4") for r in result["rows"])
    assert len(result["rows"]) < 7  # not every section


def test_topic_with_no_match_returns_no_rows(client, corpus):
    with SessionLocal() as db:
        v1, v2 = _doc_id(db, "Travel Policy", "1.0"), _doc_id(db, "Travel Policy", "2.0")
        result = compare_service.compare(db, _user(db, "admin"), v1, v2, "spaceship hangar paint")
    assert result["rows"] == []
    assert "spaceship hangar paint" in result["summary"] and result["summary_mode"] == "rule"


# ---------- synthetic sections (monkeypatched get_sections) ----------
def test_added_removed_and_similarity_alignment(client, corpus, monkeypatch):
    a_secs = [
        _section("1", "Purpose", "This policy explains how employees book business travel.", 1),
        _section("2", "Gifts", "Gifts above INR 1,000 must be declared to HR.", 2),
        {**_section("", "Approvals", "Managers approve every trip in writing before the employee books tickets.", 3),
         "section": "Approvals", "section_number": None},
    ]
    b_secs = [
        _section("1", "Purpose", "This policy explains how employees book business travel.", 11),
        {**_section("", "Trip approvals", "Managers approve every trip in writing before the employee books any tickets.", 13),
         "section": "Trip approvals", "section_number": None},
        _section("3", "Remote work", "Employees may work remotely two days per week.", 14),
    ]
    monkeypatch.setattr(compare_service, "get_sections", lambda db, doc_id, user: a_secs if doc_id == 1 else b_secs)
    monkeypatch.setattr(compare_service, "_doc_ref", lambda db, doc_id: {"id": doc_id, "title": "X", "version": str(doc_id)})

    with SessionLocal() as db:
        rows = compare_service.compare(db, _user(db, "admin"), 1, 2, None)["rows"]
    by_change = {r["change"]: r for r in rows}
    assert rows[0]["change"] == "same" and rows[0]["chunk_a"] == 1 and rows[0]["chunk_b"] == 11
    assert by_change["removed"]["section_a"] == "2. Gifts" and by_change["removed"]["section_b"] is None
    assert by_change["added"]["section_b"] == "3. Remote work" and by_change["added"]["text_a"] is None
    approvals = by_change["modified"]  # no section number → paired by text similarity
    assert approvals["section_a"] == "Approvals" and approvals["section_b"] == "Trip approvals"
    assert approvals["similarity"] >= 0.6
    assert [r["chunk_a"] or r["chunk_b"] for r in rows] == [1, 2, 3, 14]  # removed §2 stays in place


def test_llm_summary_used_when_valid(client, corpus, monkeypatch):
    def fake_chat(messages, max_tokens=300):
        assert "[A1]" in messages[1]["content"] and "[B1]" in messages[1]["content"]
        return "The claim deadline was shortened from 30 days to 15 days [A1][B1].", "fake-model"

    monkeypatch.setattr(compare_service.llm_client, "chat", fake_chat)
    with SessionLocal() as db:
        v1, v2 = _doc_id(db, "Travel Policy", "1.0"), _doc_id(db, "Travel Policy", "2.0")
        result = compare_service.compare(db, _user(db, "admin"), v1, v2, "claim submission deadline")
    assert result["summary_mode"] == "llm" and result["model"] == "fake-model"
    assert result["summary"].endswith("[A1][B1].")


def test_invalid_llm_summary_falls_back_to_rule(client, corpus, monkeypatch):
    monkeypatch.setattr(compare_service.llm_client, "chat", lambda messages, max_tokens=300: ("Everything changed.", "m"))
    with SessionLocal() as db:
        v1, v2 = _doc_id(db, "Travel Policy", "1.0"), _doc_id(db, "Travel Policy", "2.0")
        result = compare_service.compare(db, _user(db, "admin"), v1, v2, None)
    assert result["summary_mode"] == "rule" and "'30' → '15'" in result["summary"]


def test_validate_summary_accepts_grouped_markers_and_section_refs():
    labels = {"A1": "Claims must be submitted within 30 days.", "B1": "Claims must be submitted within 15 days."}
    reply = ("In §4 the claim deadline in v2.0 is 15 days instead of 30 [A1, B1]. "
             "It also now takes 45 days [ B1 ].")
    kept = compare_service.validate_summary(reply, labels)
    assert kept == "In §4 the claim deadline in v2.0 is 15 days instead of 30 [A1, B1]."  # 45 is not in B1 → dropped
