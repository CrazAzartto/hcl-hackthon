// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// TypeScript mirror of docs/ARCHITECTURE.md §6 (API contract).
// Change only together with the contract.

// ---------- Shared enums ----------
export type Role = "employee" | "auditor" | "admin";
export type DocStatus = "approved" | "draft" | "superseded" | "unknown";
export type Visibility = "public" | "internal" | "restricted";
export type FileType = "pdf" | "docx" | "txt";

export interface ApiErrorBody {
  error: { code: ErrorCode; message: string; details?: unknown[] };
}
export type ErrorCode =
  | "VALIDATION_ERROR"
  | "UNAUTHORIZED"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "CONFLICT"
  | "UNPROCESSABLE_DOCUMENT"
  | "RATE_LIMITED"
  | "INTERNAL";

// ---------- 6.1 Auth ----------
export interface LoginRequest {
  username: string;
  password: string;
}
export interface User {
  id: number;
  username: string;
  role: Role;
}
export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
  user: User;
}

// ---------- 6.2 Health ----------
export interface Health {
  status: "ok" | string;
  db: "ok" | string;
  llm: "configured" | "disabled";
  embedding_model: "loaded" | "fallback" | "not_loaded";
  documents: number;
  chunks: number;
}

// ---------- 6.3 – 6.8 Documents ----------
/** Fields sent as multipart/form-data to POST /documents (plus `file`). */
export interface DocumentUploadFields {
  title: string;
  family: string;
  version?: string;
  effective_date?: string; // YYYY-MM-DD
  status: "approved" | "draft" | "superseded";
  visibility: Visibility;
}

export interface DocumentOut {
  id: number;
  title: string;
  family: string;
  version: string | null;
  effective_date: string | null;
  status: DocStatus;
  visibility: Visibility;
  file_type: FileType;
  page_count: number | null;
  chunk_count: number;
  ingest_warnings: string[];
  file_name?: string;
  created_at?: string;
}

/** 201 response of POST /documents. */
export interface DocumentUploadResponse extends DocumentOut {
  sections: string[];
  superseded_doc_ids: number[];
}

export interface DocumentListResponse {
  items: DocumentOut[];
}

export interface DocumentSection {
  section: string;
  page_start: number | null;
  page_end: number | null;
  chunk_ids: number[];
}

export interface DocumentDetail extends DocumentOut {
  sections: DocumentSection[];
}

export interface Chunk {
  chunk_id: number;
  section: string;
  page_start: number | null;
  text: string;
}
export interface ChunkListResponse {
  items: Chunk[];
}

export interface DocumentPatch {
  status: DocStatus;
}

export interface FamilyVersion {
  id: number;
  version: string | null;
  effective_date: string | null;
  status: DocStatus;
}
export interface Family {
  family: string;
  versions: FamilyVersion[];
}
export type FamiliesResponse = Family[];

// ---------- 6.9 Search ----------
export interface SearchRequest {
  query: string;
  k?: number;
  include_superseded?: boolean;
}

export interface Passage {
  chunk_id: number;
  doc_id?: number;
  doc_title: string;
  family?: string;
  version: string | null;
  effective_date?: string | null;
  status?: DocStatus;
  section: string;
  page_start?: number | null;
  page_end?: number | null;
  text?: string;
  score_bm25?: number;
  score_vec?: number;
  score_rrf: number;
  rank: number;
}

export type VersionNoteKind =
  | "superseded_used"
  | "newer_version_exists"
  | "unknown_version"
  | "conflict"
  | "not_yet_effective";

export interface VersionNote {
  kind: VersionNoteKind;
  message: string;
  doc_ids?: number[];
  chunk_ids?: number[];
}

export interface SearchResponse {
  passages: Passage[];
  version_notes: VersionNote[];
  filtered_restricted: number;
}

// ---------- 6.10 Ask ----------
export interface AskRequest {
  question: string;
  doc_ids: number[] | null;
}

export type AnswerStatus = "answered" | "answered_with_conflict" | "abstained";
export type AnswerMode = "llm" | "extractive" | "abstained";
export type AbstainReason =
  | "no_supporting_passage"
  | "weak_evidence"
  | "contradictory_evidence"
  | "ambiguous_question"
  | "restricted_only";

export interface Citation {
  marker: string; // "S1"
  chunk_id: number;
  doc_id?: number;
  doc_title: string;
  version: string | null;
  effective_date?: string | null;
  section: string;
  page: number | null; // null for DOCX/TXT
  quote: string;
  valid: boolean;
}

export interface Conflict {
  message: string;
  chunk_ids: number[];
}

export interface AskResponse {
  query_id: number;
  status: AnswerStatus;
  answer_mode: AnswerMode;
  answer: string;
  citations: Citation[];
  confidence: number;
  version_notes: VersionNote[];
  conflicts: Conflict[];
  passages: Passage[];
  disclaimer?: string;
  latency_ms?: number;
  // Present only when status === "abstained"
  abstain_reason?: AbstainReason;
  missing_evidence?: string;
  clarifying_question?: string;
}

// ---------- 6.11 Compare ----------
export interface CompareRequest {
  doc_a_id: number;
  doc_b_id: number;
  topic?: string | null;
}

export type DiffOpKind = "equal" | "insert" | "delete";
export interface DiffOp {
  op: DiffOpKind;
  text: string;
}

export type ChangeKind = "same" | "modified" | "added" | "removed";

export interface CompareRow {
  section_a: string | null;
  section_b: string | null;
  similarity: number;
  change: ChangeKind;
  text_a: string | null;
  text_b: string | null;
  diff: DiffOp[];
  chunk_a: number | null;
  chunk_b: number | null;
}

export interface CompareDocRef {
  id: number;
  title: string;
  version: string | null;
}

export interface CompareResponse {
  query_id: number;
  doc_a: CompareDocRef;
  doc_b: CompareDocRef;
  rows: CompareRow[];
  summary: string;
  summary_mode: "llm" | "rule";
}

// ---------- 6.12 – 6.14 Queries / audit / feedback ----------
export type Rating = "up" | "down";
export type FeedbackIssue = "wrong" | "missing_citation" | "outdated" | "should_abstain" | "other";

export interface QueryListItem {
  query_id: number;
  user: string;
  question: string;
  status: AnswerStatus;
  answer_mode: AnswerMode;
  confidence: number;
  rating: Rating | null;
  created_at: string;
}
export interface QueryListResponse {
  items: QueryListItem[];
  total: number;
}

export interface FeedbackRequest {
  rating: Rating;
  issue?: FeedbackIssue | null;
  comment?: string | null;
}
export interface FeedbackResponse {
  feedback_id: number;
}
export interface Feedback extends FeedbackRequest {
  feedback_id?: number;
  user?: string;
  created_at?: string;
}

/** Full audit record. Passages the viewer can't see have text "[restricted passage]". */
export interface QueryDetail extends AskResponse {
  user?: string;
  question: string;
  kind?: "ask" | "compare";
  model?: string | null;
  created_at: string;
  feedback: Feedback[];
}

// ---------- 6.15 Metrics ----------
export interface Metrics {
  usage: { questions: number; answered: number; abstained: number; with_conflict: number; compare: number };
  modes: { llm: number; extractive: number };
  feedback: { up: number; down: number; helpful_rate: number };
  latency: { median_ms: number; p95_ms: number };
  time_to_answer: { assisted_median_s: number; manual_baseline_median_s: number | null };
  offline_eval: {
    run_at: string;
    recall_at_1?: number | null;
    recall_at_5: number | null;
    mrr: number | null;
    citation_correctness: number | null;
    grounded_accuracy: number | null;
    abstention_precision: number | null;
    abstention_recall: number | null;
    restricted_leak_rate: number | null;
    current_version_rate: number | null;
  } | null;
}
