"""Internal data shapes passed between modules (ARCHITECTURE.md §4.1). Owner: Monika (Member 1 – Backend & System Integration).

Plain dicts (TypedDict) so they serialise straight to JSON and are easy to explain.
"""
from typing import Literal, TypedDict


class Passage(TypedDict):
    chunk_id: int
    doc_id: int
    doc_title: str
    family: str
    version: str | None
    effective_date: str | None  # YYYY-MM-DD
    status: str
    visibility: str
    section: str
    page_start: int | None
    page_end: int | None
    text: str
    score_bm25: float
    score_vec: float
    score_rrf: float
    rank: int


NoteKind = Literal["superseded_used", "newer_version_exists", "unknown_version", "conflict", "not_yet_effective"]


class VersionNote(TypedDict):
    kind: NoteKind
    message: str
    doc_ids: list[int]
    chunk_ids: list[int]


class Section(TypedDict):
    section: str
    section_number: str | None
    page_start: int | None
    page_end: int | None
    text: str
    chunk_ids: list[int]


class AnswerResult(TypedDict, total=False):
    """Returned by qa.answer — the §6.10 /ask response without query_id / latency_ms."""
    status: str  # answered | answered_with_conflict | abstained
    answer_mode: str  # llm | extractive | abstained
    answer: str
    citations: list[dict]
    confidence: float
    abstain_reason: str | None
    missing_evidence: str | None
    clarifying_question: str | None
    version_notes: list[VersionNote]
    conflicts: list[dict]
    model: str | None


class CompareResult(TypedDict, total=False):
    """Returned by compare.compare — the §6.11 response without query_id."""
    doc_a: dict
    doc_b: dict
    rows: list[dict]
    summary: str
    summary_mode: str  # llm | rule
