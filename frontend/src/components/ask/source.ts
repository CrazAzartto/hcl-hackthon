// One shape for "a piece of evidence" so citations and retrieved passages can both open the source drawer.
import type { AbstainReason, Citation, FeedbackIssue, Passage, VersionNoteKind } from "../../api/types";

export interface SourceRef {
  chunk_id: number;
  doc_id?: number;
  doc_title: string;
  version: string | null;
  effective_date?: string | null;
  section: string;
  page: number | null;
  quote?: string;
  marker?: string;
  valid?: boolean;
}

export const fromCitation = (c: Citation): SourceRef => ({ ...c });

export const fromPassage = (p: Passage): SourceRef => ({
  chunk_id: p.chunk_id,
  doc_id: p.doc_id,
  doc_title: p.doc_title,
  version: p.version,
  effective_date: p.effective_date,
  section: p.section,
  page: p.page_start ?? null,
  quote: p.text,
});

/** "v2.0 · §4. Claims submission · p. 3". Page is left out for DOCX/TXT sources (page null). */
export function sourceLocation(s: Pick<SourceRef, "version" | "section" | "page">): string {
  return [s.version ? `v${s.version}` : "No version", s.section && `§${s.section}`, s.page != null && `p. ${s.page}`]
    .filter(Boolean)
    .join(" · ");
}

export const ABSTAIN_LABELS: Record<AbstainReason, string> = {
  no_supporting_passage: "No supporting passage found",
  weak_evidence: "Evidence too weak to answer",
  contradictory_evidence: "Documents contradict each other",
  ambiguous_question: "Question is ambiguous",
  restricted_only: "Not available to you",
};

export const NOTE_LABELS: Record<VersionNoteKind, string> = {
  superseded_used: "Superseded version used",
  newer_version_exists: "Older version ignored",
  unknown_version: "Unknown version",
  conflict: "Conflict",
  not_yet_effective: "Not yet effective",
};

export const ISSUE_OPTIONS: { value: FeedbackIssue; label: string }[] = [
  { value: "wrong", label: "Answer is wrong" },
  { value: "missing_citation", label: "Missing or wrong citation" },
  { value: "outdated", label: "Uses an outdated version" },
  { value: "should_abstain", label: "Should not have answered" },
  { value: "other", label: "Other" },
];

export const LOW_CONFIDENCE = 0.4;
