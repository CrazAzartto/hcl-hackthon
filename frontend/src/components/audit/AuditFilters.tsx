// Owner: Monika (M8) — the four review filters as a single row of chips.
import clsx from "clsx";
import type { AnswerStatus, Rating } from "../../api/types";

export type AuditFilterKey = "all" | "abstained" | "conflict" | "down";

export const AUDIT_FILTERS: { key: AuditFilterKey; label: string; status?: AnswerStatus; rating?: Rating }[] = [
  { key: "all", label: "All" },
  { key: "abstained", label: "Abstained", status: "abstained" },
  { key: "conflict", label: "Answered with conflict", status: "answered_with_conflict" },
  { key: "down", label: "Thumbs down", rating: "down" },
];

export function AuditFilters({ value, onChange }: { value: AuditFilterKey; onChange: (k: AuditFilterKey) => void }) {
  return (
    <div role="group" aria-label="Filter queries" className="flex flex-wrap gap-2">
      {AUDIT_FILTERS.map((f) => {
        const active = f.key === value;
        return (
          <button
            key={f.key}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(f.key)}
            className={clsx(
              "h-8 rounded-full border px-3 text-sm transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1",
              active
                ? "border-primary bg-primary-soft font-medium text-primary-text"
                : "border-border bg-surface text-ink-muted hover:border-slate-300 hover:text-ink",
            )}
          >
            {f.label}
          </button>
        );
      })}
    </div>
  );
}
