"""Text extraction for PDF / DOCX / TXT (FR-01). Owner: Gayathri (Member 2 – Document Processing & Ingestion).

Output is a flat list of Line objects. Each line keeps:
  - page: page number for PDFs (1-based), None for DOCX/TXT (they have no fixed pages)
  - heading_style: True when the source marks it as a heading (DOCX Heading/Title style, Markdown '#')
Section detection (sections.py) works on these lines.
"""
import io
import re
from dataclasses import dataclass

from docx import Document as DocxDocument
from docx.table import Table
from pypdf import PdfReader


@dataclass
class Line:
    text: str
    page: int | None = None
    heading_style: bool = False


_MD_HEADING = re.compile(r"^\s*#{1,6}\s+")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\x00", "")).strip()


def parse_pdf(data: bytes) -> list[Line]:
    reader = PdfReader(io.BytesIO(data))
    lines: list[Line] = []
    for page_no, page in enumerate(reader.pages, start=1):
        for raw in (page.extract_text() or "").splitlines():
            text = _clean(raw)
            if text:
                lines.append(Line(text, page_no))
    return lines


def parse_docx(data: bytes) -> list[Line]:
    doc = DocxDocument(io.BytesIO(data))
    lines: list[Line] = []
    # Paragraphs and tables in the order they appear, so a table stays in the section that holds it.
    for block in doc.iter_inner_content():
        if isinstance(block, Table):  # one line per row, cells joined with " | "
            for row in block.rows:
                text = _clean(" | ".join(cell.text for cell in row.cells))
                if text:
                    lines.append(Line(text, None, False))
            continue
        text = _clean(block.text)
        if not text:
            continue
        style = (block.style.name or "").lower() if block.style is not None else ""
        is_heading = style.startswith("heading") or style == "title"
        lines.append(Line(text, None, is_heading))
    return lines


def parse_txt(data: bytes) -> list[Line]:
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = data.decode("latin-1")
    lines: list[Line] = []
    for raw in content.splitlines():
        is_md_heading = bool(_MD_HEADING.match(raw))
        text = _clean(_MD_HEADING.sub("", raw))
        if text:
            lines.append(Line(text, None, is_md_heading))
    return lines


PARSERS = {"pdf": parse_pdf, "docx": parse_docx, "txt": parse_txt}


def parse(data: bytes, file_type: str) -> list[Line]:
    """Raise ValueError if the file can't be read at all; return [] if it has no text layer."""
    try:
        return PARSERS[file_type](data)
    except KeyError:
        raise ValueError(f"unsupported file type: {file_type}")
    except Exception as exc:  # corrupt / truncated files
        raise ValueError(f"could not read {file_type} file: {exc.__class__.__name__}") from exc


def page_count(lines: list[Line]) -> int | None:
    pages = [l.page for l in lines if l.page is not None]
    return max(pages) if pages else None
