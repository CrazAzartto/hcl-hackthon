// Owner: Monika (M7) — summary of the differences with [A1]/[B1] markers rendered as chips.
// Hover/focus shows which document and section a marker points to; click jumps to that row.
import clsx from "clsx";
import { ListChecks, Sparkles } from "lucide-react";
import { Fragment } from "react";
import type { CompareResponse } from "../../api/types";
import { Badge, Card } from "../ui";
import { MARKER_PATTERN, resolveMarker, type MarkerTarget } from "./markers";

export function CompareSummary({
  response,
  onJump,
}: {
  response: CompareResponse;
  onJump: (rowIndex: number) => void;
}) {
  const parts = response.summary.split(MARKER_PATTERN); // markers land at odd indexes
  const llm = response.summary_mode === "llm";

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-3">
        <h2 className="text-base font-semibold text-ink">Summary of changes</h2>
        {llm ? (
          <Badge tone="primary">
            <Sparkles className="h-3 w-3" aria-hidden /> LLM
          </Badge>
        ) : (
          <Badge tone="neutral">
            <ListChecks className="h-3 w-3" aria-hidden /> Rule-based
          </Badge>
        )}
      </div>
      <div className="px-5 py-4">
        <p className="text-sm leading-7 text-ink">
          {parts.map((part, i) =>
            i % 2 === 1 ? (
              <MarkerChip key={i} marker={part} target={resolveMarker(part, response.rows)} response={response} onJump={onJump} />
            ) : (
              <Fragment key={i}>{part}</Fragment>
            ),
          )}
        </p>
        <p className="mt-2 text-xs text-ink-muted">
          {llm
            ? "Written by the language model from the rows below. Markers point to the section they come from."
            : "Generated from the diff rows below (the language model was not used)."}
        </p>
      </div>
    </Card>
  );
}

function MarkerChip({
  marker,
  target,
  response,
  onJump,
}: {
  marker: string;
  target?: MarkerTarget;
  response: CompareResponse;
  onJump: (rowIndex: number) => void;
}) {
  const doc = target?.side === "A" ? response.doc_a : response.doc_b;
  const section = target ? (target.side === "A" ? target.row.section_a : target.row.section_b) : null;
  const where = target
    ? `Document ${target.side} · ${doc.title}${doc.version ? ` v${doc.version}` : ""}${section ? ` · §${section}` : ""}`
    : "Not found in the rows below";

  return (
    <span className="group relative inline-block align-baseline">
      <button
        type="button"
        disabled={!target}
        onClick={() => target && onJump(target.rowIndex)}
        aria-label={`Marker ${marker}: ${where}`}
        className={clsx(
          "ml-0.5 inline-flex h-5 items-center rounded px-1.5 font-mono text-xs font-medium leading-none transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1",
          target
            ? "bg-primary-soft text-primary-text hover:bg-indigo-100"
            : "cursor-not-allowed border border-dashed border-rose-300 bg-rose-50 text-rose-700",
        )}
      >
        {marker}
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 hidden w-64 -translate-x-1/2 rounded border border-border bg-surface px-3 py-2 text-left text-xs leading-5 text-ink shadow-lg group-focus-within:block group-hover:block"
      >
        {where}
        {target && <span className="block text-ink-muted">Click to jump to this row</span>}
      </span>
    </span>
  );
}
