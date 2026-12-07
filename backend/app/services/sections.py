"""Section (heading) detection (ARCHITECTURE §7.1 step 4). Owner: Gayathri (Member 2 – Document Processing & Ingestion).

A line is a heading when the source styles it as one (DOCX Heading style, Markdown '#') or when it
looks like one:
  - numbered:  "4. Claims Submission", "4.2 Late claims", "4) Scope"
  - "Section 4 ..." / "Section 4: ..."
  - ALL CAPS line: "GENERAL PROVISIONS"
Numbered lines that read like sentences (end with '.', or are long) are treated as body text, so
numbered list items inside a section don't become headings.
"""
import re
from dataclasses import dataclass, field

from app.services.parsers import Line

_NUMBERED = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+([A-Z].{0,80})$")
_SECTION_WORD = re.compile(r"^Section\s+(\d+(?:\.\d+)*)\b[:.\-\s]*(.*)$", re.IGNORECASE)
_ALL_CAPS = re.compile(r"^[A-Z][A-Z \-&/]{3,60}$")
_MAX_HEADING_WORDS = 10

PREAMBLE = "Document header"


@dataclass
class DetectedSection:
    section: str  # heading text, e.g. "4. Claims Submission"
    number: str | None  # "4" / "4.2" / None
    page_start: int | None
    page_end: int | None
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(self.lines).strip()


def _looks_like_sentence(text: str) -> bool:
    return text.endswith((".", ";", ",", ":")) or len(text.split()) > _MAX_HEADING_WORDS


def heading_number(line: Line) -> tuple[bool, str | None]:
    """(is_heading, section_number)."""
    text = line.text
    m = _NUMBERED.match(text)
    if m:
        if _looks_like_sentence(m.group(2)):
            return False, None
        return True, m.group(1)
    m = _SECTION_WORD.match(text)
    if m and len(text.split()) <= _MAX_HEADING_WORDS + 1:
        return True, m.group(1)
    if line.heading_style:
        m = re.match(r"^(\d+(?:\.\d+)*)[.)]?\s", text)
        return True, (m.group(1) if m else None)
    if _ALL_CAPS.match(text) and len(text.split()) <= _MAX_HEADING_WORDS:
        return True, None
    return False, None


def detect_sections(lines: list[Line]) -> list[DetectedSection]:
    sections: list[DetectedSection] = []
    current: DetectedSection | None = None
    for line in lines:
        is_heading, number = heading_number(line)
        if is_heading:
            current = DetectedSection(line.text, number, line.page, line.page)
            sections.append(current)
            continue
        if current is None:  # text before the first heading: title, version, effective date
            current = DetectedSection(PREAMBLE, None, line.page, line.page)
            sections.append(current)
        current.lines.append(line.text)
        if line.page is not None:
            current.page_end = line.page
            if current.page_start is None:
                current.page_start = line.page
    # Drop headings with no body (e.g. a document title styled as a heading) by merging forward.
    merged: list[DetectedSection] = []
    for sec in sections:
        if merged and not merged[-1].lines and merged[-1].number is None and sec.section != PREAMBLE:
            prev = merged.pop()
            sec = DetectedSection(sec.section, sec.number, prev.page_start or sec.page_start, sec.page_end, sec.lines)
        merged.append(sec)
    return [s for s in merged if s.lines]
