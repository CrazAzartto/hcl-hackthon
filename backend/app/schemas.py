"""Pydantic request/response models — ARCHITECTURE.md §6 (API contract). Owner: Monika (Member 1 – Backend & System Integration)."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["employee", "auditor", "admin"]
DocStatus = Literal["approved", "draft", "superseded", "unknown"]
Visibility = Literal["public", "internal", "restricted"]


# ---------- 6.1 / 6.2 auth + health ----------
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Role


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class HealthOut(BaseModel):
    status: str
    db: str
    llm: Literal["configured", "disabled"]
    embedding_model: Literal["loaded", "fallback", "not_loaded"]
    documents: int
    chunks: int


# ---------- 6.3 – 6.8 documents ----------
class SectionInfo(BaseModel):
    section: str
    page_start: int | None = None
    page_end: int | None = None
    chunk_ids: list[int] = []


class DocumentOut(BaseModel):
    id: int
    title: str
    family: str
    version: str | None
    effective_date: date | None
    status: DocStatus
    visibility: Visibility
    file_name: str
    file_type: str
    page_count: int | None
    chunk_count: int = 0
    created_at: datetime | None = None
    ingest_warnings: list[str] = []


class DocumentCreated(DocumentOut):
    sections: list[str] = []
    superseded_doc_ids: list[int] = []


class DocumentDetail(DocumentOut):
    sections: list[SectionInfo] = []


class DocumentList(BaseModel):
    items: list[DocumentOut]


class DocumentPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    status: DocStatus | None = None
    visibility: Visibility | None = None
    version: str | None = Field(default=None, max_length=32)
    effective_date: date | None = None


class ChunkOut(BaseModel):
    chunk_id: int
    section: str
    section_number: str | None = None
    page_start: int | None
    page_end: int | None = None
    text: str


class ChunkList(BaseModel):
    items: list[ChunkOut]


class FamilyVersion(BaseModel):
    id: int
    version: str | None
    effective_date: date | None
    status: DocStatus
    visibility: Visibility | None = None


class FamilyOut(BaseModel):
    family: str
    versions: list[FamilyVersion]


# ---------- 6.9 search ----------
class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    k: int = Field(default=8, ge=1, le=20)
    include_superseded: bool = False
    doc_ids: list[int] | None = None


class PassageOut(BaseModel):
    chunk_id: int
    doc_id: int
    doc_title: str
    family: str | None = None
    version: str | None
    effective_date: str | None = None
    status: str
    section: str
    page_start: int | None
    page_end: int | None = None
    text: str
    score_bm25: float | None = None
    score_vec: float | None = None
    score_rrf: float
    rank: int


class VersionNoteOut(BaseModel):
    kind: str
    message: str
    doc_ids: list[int] = []
    chunk_ids: list[int] = []


class SearchResponse(BaseModel):
    passages: list[PassageOut]
    version_notes: list[VersionNoteOut]
    filtered_restricted: int


# ---------- 6.10 ask ----------
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    doc_ids: list[int] | None = None


class CitationOut(BaseModel):
    marker: str
    chunk_id: int
    doc_id: int | None = None
    doc_title: str | None = None
    version: str | None = None
    effective_date: str | None = None
    section: str | None = None
    page: int | None = None
    quote: str
    valid: bool = True


class ConflictOut(BaseModel):
    message: str
    chunk_ids: list[int] = []


class PassageBrief(BaseModel):
    chunk_id: int
    rank: int
    doc_id: int | None = None
    doc_title: str
    version: str | None
    section: str
    page_start: int | None = None
    score_rrf: float


class AskResponse(BaseModel):
    query_id: int
    status: Literal["answered", "answered_with_conflict", "abstained"]
    answer_mode: Literal["llm", "extractive", "abstained"]
    answer: str
    abstain_reason: str | None = None
    missing_evidence: str | None = None
    clarifying_question: str | None = None
    citations: list[CitationOut] = []
    confidence: float
    version_notes: list[VersionNoteOut] = []
    conflicts: list[ConflictOut] = []
    passages: list[PassageBrief] = []
    disclaimer: str = "Document-grounded information, not legal or compliance approval."
    latency_ms: int


# ---------- 6.11 compare ----------
class CompareRequest(BaseModel):
    doc_a_id: int
    doc_b_id: int
    topic: str | None = Field(default=None, max_length=300)


class DiffOp(BaseModel):
    op: Literal["equal", "delete", "insert"]
    text: str


class CompareRow(BaseModel):
    section_a: str | None
    section_b: str | None
    similarity: float
    change: Literal["same", "modified", "added", "removed"]
    text_a: str | None
    text_b: str | None
    diff: list[DiffOp] = []
    chunk_a: int | None = None
    chunk_b: int | None = None


class DocRef(BaseModel):
    id: int
    title: str
    version: str | None


class CompareResponse(BaseModel):
    query_id: int
    doc_a: DocRef
    doc_b: DocRef
    rows: list[CompareRow]
    summary: str
    summary_mode: Literal["llm", "rule"]


# ---------- 6.12 – 6.14 queries + feedback ----------
class QueryListItem(BaseModel):
    query_id: int
    user: str
    question: str
    status: str | None
    answer_mode: str | None
    confidence: float | None
    rating: str | None
    created_at: datetime


class QueryList(BaseModel):
    items: list[QueryListItem]
    total: int


class FeedbackIn(BaseModel):
    rating: Literal["up", "down"]
    issue: Literal["wrong", "missing_citation", "outdated", "should_abstain", "other"] | None = None
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackCreated(BaseModel):
    feedback_id: int


class FeedbackOut(BaseModel):
    feedback_id: int
    user: str
    rating: str
    issue: str | None = None
    comment: str | None = None
    created_at: datetime


class QueryPassageOut(BaseModel):
    """A logged passage, rebuilt from its chunk id. Hidden from viewers who can't see the document."""
    chunk_id: int | None
    rank: int
    doc_id: int | None = None
    doc_title: str | None = None
    version: str | None = None
    section: str | None = None
    page_start: int | None = None
    score_rrf: float
    used_in_answer: bool = False
    text: str


class QueryDetail(BaseModel):
    """§6.13 — the §6.10 answer as logged, plus who asked, when, and the feedback."""
    query_id: int
    kind: str
    question: str
    user: str
    created_at: datetime
    status: str | None
    answer_mode: str | None
    answer: str | None
    abstain_reason: str | None = None
    missing_evidence: str | None = None  # not persisted (no column in §5) → always null
    clarifying_question: str | None = None  # not persisted (no column in §5) → always null
    citations: list[CitationOut] = []
    confidence: float | None
    version_notes: list[VersionNoteOut] = []
    conflicts: list[ConflictOut] = []
    passages: list[QueryPassageOut] = []
    disclaimer: str = "Document-grounded information, not legal or compliance approval."
    latency_ms: int | None = None
    model: str | None = None
    feedback: list[FeedbackOut] = []


# ---------- 6.15 metrics ----------
class UsageMetrics(BaseModel):
    questions: int
    answered: int  # status answered OR answered_with_conflict
    abstained: int
    with_conflict: int
    compare: int


class ModeMetrics(BaseModel):
    llm: int
    extractive: int


class FeedbackMetrics(BaseModel):
    up: int
    down: int
    helpful_rate: float


class LatencyMetrics(BaseModel):
    median_ms: int
    p95_ms: int


class TimeToAnswer(BaseModel):
    assisted_median_s: float
    manual_baseline_median_s: float | None = None  # null until data/manual_baseline.json has a median


class OfflineEval(BaseModel):
    """Merged eval/results/retrieval.json + answers.json; a field is null when its file/key is missing."""
    run_at: str | None = None
    recall_at_5: float | None = None
    mrr: float | None = None
    citation_correctness: float | None = None
    grounded_accuracy: float | None = None
    abstention_precision: float | None = None
    abstention_recall: float | None = None
    restricted_leak_rate: float | None = None
    current_version_rate: float | None = None


class MetricsResponse(BaseModel):
    usage: UsageMetrics
    modes: ModeMetrics
    feedback: FeedbackMetrics
    latency: LatencyMetrics
    time_to_answer: TimeToAnswer
    offline_eval: OfflineEval | None = None  # null when neither eval results file exists
