// Compact list of cited sources under an answer (marker, document, location, quote).
import clsx from "clsx";
import { ChevronRight } from "lucide-react";
import { sourceLocation, type SourceRef } from "./source";

export function SourceList({ sources, onOpen }: { sources: SourceRef[]; onOpen: (s: SourceRef) => void }) {
  if (sources.length === 0) return null;
  return (
    <ul className="divide-y divide-border rounded border border-border">
      {sources.map((s) => (
        <li key={`${s.marker}-${s.chunk_id}`}>
          <button
            type="button"
            onClick={() => onOpen(s)}
            className="group flex w-full items-start gap-3 px-3 py-2.5 text-left transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary"
          >
            <span
              className={clsx(
                "mt-0.5 inline-flex h-5 shrink-0 items-center rounded px-1.5 font-mono text-xs font-medium",
                s.valid === false
                  ? "border border-dashed border-rose-300 bg-rose-50 text-rose-700"
                  : "bg-primary-soft text-primary-text",
              )}
            >
              {s.marker}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium text-ink">
                {s.doc_title} <span className="font-normal text-ink-muted">· {sourceLocation(s)}</span>
              </span>
              {s.quote && <span className="mt-0.5 line-clamp-2 block text-xs text-ink-muted">&ldquo;{s.quote}&rdquo;</span>}
              {s.valid === false && <span className="mt-0.5 block text-xs font-medium text-rose-700">Not verified</span>}
            </span>
            <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-slate-400 group-hover:text-ink-muted" aria-hidden />
          </button>
        </li>
      ))}
    </ul>
  );
}
