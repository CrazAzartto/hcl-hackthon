// Owner: Monika (M8) — compact status / mode / confidence / rating cells for the audit table and drawer.
// Fields can be null for compare records (no answer status), so every helper accepts null.
import clsx from "clsx";
import { CheckCircle2, GitCompare, Info, Scale, ThumbsDown, ThumbsUp } from "lucide-react";
import type { AnswerMode, AnswerStatus, Rating } from "../../api/types";
import { ModeChip } from "../ask/AnswerBadges";
import { LOW_CONFIDENCE } from "../ask/source";
import { Badge } from "../ui";

export function AnswerStatusBadge({ status, kind }: { status: AnswerStatus | null; kind?: string }) {
  if (status === "answered") {
    return (
      <Badge tone="success">
        <CheckCircle2 className="h-3 w-3" aria-hidden /> Answered
      </Badge>
    );
  }
  if (status === "answered_with_conflict") {
    return (
      <Badge tone="warning">
        <Scale className="h-3 w-3" aria-hidden /> With conflict
      </Badge>
    );
  }
  if (status === "abstained") {
    return (
      <Badge tone="neutral">
        <Info className="h-3 w-3" aria-hidden /> Abstained
      </Badge>
    );
  }
  if (kind === "compare") {
    return (
      <Badge tone="info">
        <GitCompare className="h-3 w-3" aria-hidden /> Compare
      </Badge>
    );
  }
  return <span className="text-ink-muted">{"—"}</span>;
}

export function ModeCell({ mode }: { mode: AnswerMode | null }) {
  if (mode === "llm" || mode === "extractive") return <ModeChip mode={mode} />;
  return <span className="text-ink-muted">{"—"}</span>;
}

export function ConfidenceCell({ value }: { value: number | null }) {
  if (value === null || value === undefined) return <span className="text-ink-muted">{"—"}</span>;
  const low = value < LOW_CONFIDENCE;
  return (
    <span className={clsx("tabular-nums", low ? "font-medium text-amber-700" : "text-ink")}>
      {Math.round(value * 100)}%{low && <span className="sr-only"> (low)</span>}
    </span>
  );
}

export function RatingIcon({ rating }: { rating: Rating | null }) {
  if (rating === "up") {
    return (
      <span className="inline-flex items-center text-success" title="Helpful">
        <ThumbsUp className="h-4 w-4" aria-hidden />
        <span className="sr-only">Helpful</span>
      </span>
    );
  }
  if (rating === "down") {
    return (
      <span className="inline-flex items-center text-danger" title="Not helpful">
        <ThumbsDown className="h-4 w-4" aria-hidden />
        <span className="sr-only">Not helpful</span>
      </span>
    );
  }
  return (
    <span className="text-ink-muted">
      {"—"}
      <span className="sr-only">No rating</span>
    </span>
  );
}
