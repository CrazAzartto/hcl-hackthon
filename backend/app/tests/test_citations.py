"""Citation validator (§7.3 step 3): markers must exist and the cited passage must support the sentence."""
from app.services import citations
from app.tests.test_abstain import make_passage

TRAVEL = make_passage(41, "Claims must be submitted within 15 days of trip completion. Late claims are rejected.")
EXPENSE = make_passage(52, "Meal expenses are reimbursed up to INR 1,500 per day per employee.",
                       title="Expense Reimbursement SOP", version="1.2", section="3. Meal Limits", page=None, doc_id=3)
PASSAGES = [TRAVEL, EXPENSE]


def test_parse_markers_variants():
    assert citations.parse_markers("x [S1][S3].") == [1, 3]
    assert citations.parse_markers("x [S1, S2] and [s2]") == [1, 2]
    assert citations.parse_markers("no marker") == []


def test_valid_answer_is_kept_with_citation_shape():
    text, cites, rate = citations.validate("Travel expense claims must be submitted within 15 days of trip completion [S1].", PASSAGES)
    assert "15 days" in text and rate == 1.0
    c = cites[0]
    assert c == {**c, "marker": "S1", "chunk_id": 41, "doc_id": 7, "doc_title": "Travel Policy", "version": "2.0",
                 "section": "4. Claims Submission", "page": 3, "valid": True}
    assert c["quote"] == "Claims must be submitted within 15 days of trip completion."


def test_uncited_sentence_is_dropped():
    text, cites, rate = citations.validate(
        "Claims must be submitted within 15 days [S1]. Managers can always approve late claims.", PASSAGES)
    assert "Managers" not in text and rate == 0.5 and len(cites) == 1


def test_marker_for_missing_passage_is_dropped():
    text, cites, _ = citations.validate("Claims must be submitted within 15 days [S9].", PASSAGES)
    assert text == "" and cites == []


def test_unsupported_sentence_is_dropped():
    text, _, _ = citations.validate("The CEO personally approves every hotel booking in Paris [S1].", PASSAGES)
    assert text == ""


def test_number_match_counts_as_support():
    text, _, _ = citations.validate("Reimbursement is capped at INR 1,500 [S2].", PASSAGES)
    assert "1,500" in text


def test_extra_unsupported_marker_is_flagged_invalid():
    text, cites, _ = citations.validate("Claims must be submitted within 15 days of trip completion [S1][S2].", PASSAGES)
    by_marker = {c["marker"]: c["valid"] for c in cites}
    assert text and by_marker == {"S1": True, "S2": False}


def test_page_is_null_for_docx_sources():
    _, cites, _ = citations.validate("Meals are reimbursed up to INR 1,500 per day [S2].", PASSAGES)
    assert cites[0]["page"] is None and cites[0]["section"] == "3. Meal Limits"
