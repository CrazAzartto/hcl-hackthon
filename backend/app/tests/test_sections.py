"""Owner: Gayathri (Member 2 – Document Processing & Ingestion)."""
from app.services.parsers import Line, parse_txt
from app.services.sections import PREAMBLE, detect_sections, heading_number


def test_numbered_headings_and_preamble():
    lines = parse_txt(
        b"Travel Policy\nVersion: 2.0\n\n4. Claims Submission\nClaims must be submitted within 15 days.\n"
        b"4.1 Late claims\nLate claims need approval.\n"
    )
    secs = detect_sections(lines)
    assert [s.section for s in secs] == [PREAMBLE, "4. Claims Submission", "4.1 Late claims"]
    assert secs[1].number == "4" and secs[2].number == "4.1"
    assert "15 days" in secs[1].text


def test_numbered_sentence_is_not_a_heading():
    assert heading_number(Line("1. Submit the form in the portal before the deadline.")) == (False, None)
    assert heading_number(Line("1. Purpose")) == (True, "1")


def test_section_word_caps_and_markdown_headings():
    assert heading_number(Line("Section 5: Exceptions"))[0]
    assert heading_number(Line("GENERAL PROVISIONS"))[0]
    secs = detect_sections(parse_txt(b"## About us\nWe ship things.\n"))
    assert secs[0].section == "About us"


def test_pdf_pages_tracked():
    lines = [Line("1. Scope", 1), Line("Applies to all.", 1), Line("2. Rules", 2), Line("Rule text", 2), Line("more", 3)]
    secs = detect_sections(lines)
    assert (secs[1].page_start, secs[1].page_end) == (2, 3)
