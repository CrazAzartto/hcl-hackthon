"""Section-aware chunking (ARCHITECTURE §7.1 step 5). Owner: Gayathri (Member 2 – Document Processing & Ingestion).

One chunk per section. Sections longer than MAX_CHARS are split on sentence boundaries, and each
new piece starts with up to OVERLAP_CHARS of the previous piece's last sentences, so a clause cut at
a boundary is still readable in one chunk. Every chunk keeps its section label and page range.
"""
import re
from dataclasses import dataclass

from app.services.sections import DetectedSection

MAX_CHARS = 900
OVERLAP_CHARS = 150

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")


@dataclass
class ChunkDraft:
    section: str
    section_number: str | None
    page_start: int | None
    page_end: int | None
    text: str


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(text) if s.strip()]


def _hard_split(sentence: str, limit: int) -> list[str]:
    """A single 'sentence' longer than the limit (e.g. a table row) is cut on word boundaries."""
    words, parts, current = sentence.split(), [], ""
    for word in words:
        if current and len(current) + 1 + len(word) > limit:
            parts.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        parts.append(current)
    return parts


def _overlap_tail(sentences: list[str]) -> list[str]:
    tail, size = [], 0
    for sentence in reversed(sentences):
        if size + len(sentence) > OVERLAP_CHARS:
            break
        tail.insert(0, sentence)
        size += len(sentence) + 1
    return tail


def split_text(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    sentences: list[str] = []
    for s in split_sentences(text):
        sentences.extend(_hard_split(s, max_chars) if len(s) > max_chars else [s])
    pieces, current = [], []
    for sentence in sentences:
        if current and len(" ".join(current + [sentence])) > max_chars:
            pieces.append(" ".join(current))
            current = _overlap_tail(current)
            if len(" ".join(current + [sentence])) > max_chars:
                current = []
        current.append(sentence)
    if current:
        pieces.append(" ".join(current))
    return pieces


def chunk_sections(sections: list[DetectedSection], max_chars: int = MAX_CHARS) -> list[ChunkDraft]:
    chunks: list[ChunkDraft] = []
    for sec in sections:
        for piece in split_text(sec.text, max_chars):
            chunks.append(ChunkDraft(sec.section, sec.number, sec.page_start, sec.page_end, piece))
    return chunks
