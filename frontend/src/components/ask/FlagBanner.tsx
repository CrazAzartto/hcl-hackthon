// Amber banners: conflicting policies (both sides cited, never merged) and version notes.
import { AlertTriangle, History, Scale } from "lucide-react";
import { useId } from "react";
import type { Conflict, VersionNote } from "../../api/types";
import { CitationChip } from "./CitationChip";
import { NOTE_LABELS, sourceLocation, type SourceRef } from "./source";

export function ConflictBanner({
  conflicts,
  sources,
  onOpenSource,
}: {
  conflicts: Conflict[];
  sources: SourceRef[];
  onOpenSource: (s: SourceRef) => void;
}) {
  const titleId = useId();
  if (conflicts.length === 0) return null;
  return (
    <section role="alert" aria-labelledby={titleId} className="rounded border border-amber-300 bg-amber-50 p-4">
      <div className="flex items-start gap-3">
        <Scale className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" aria-hidden />
        <div className="min-w-0 flex-1">
          <h3 id={titleId} className="text-sm font-semibold text-amber-900">
            Policies disagree — confirm with the policy owner before acting
          </h3>
          {conflicts.map((c, i) => {
            const sides = c.chunk_ids
              .map((id) => sources.find((s) => s.chunk_id === id))
              .filter((s): s is SourceRef => s !== undefined);
            return (
              <div key={i} className="mt-2">
                <p className="text-sm text-amber-900">{c.message}</p>
                {sides.length > 0 && (
                  <div className="mt-3 grid gap-2 sm:grid-cols-2">
                    {sides.map((s) => (
                      <div key={s.chunk_id} className="rounded border border-amber-200 bg-surface p-3">
                        <div className="flex items-center gap-1.5">
                          {s.marker && <CitationChip marker={s.marker} source={s} onOpen={onOpenSource} />}
                          <span className="truncate text-sm font-medium text-ink">{s.doc_title}</span>
                        </div>
                        <p className="mt-0.5 text-xs text-ink-muted">{sourceLocation(s)}</p>
                        {s.quote && <p className="mt-2 text-sm text-ink">&ldquo;{s.quote}&rdquo;</p>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export function VersionNotesBanner({ notes, hideConflictNotes }: { notes: VersionNote[]; hideConflictNotes: boolean }) {
  // A "conflict" note repeats what the conflict banner already shows.
  const shown = hideConflictNotes ? notes.filter((n) => n.kind !== "conflict") : notes;
  if (shown.length === 0) return null;
  return (
    <section aria-label="Version notes" className="rounded border border-amber-200 bg-amber-50/60 px-4 py-3">
      <ul className="space-y-1.5">
        {shown.map((n, i) => {
          const Icon = n.kind === "conflict" ? AlertTriangle : History;
          return (
            <li key={i} className="flex items-start gap-2.5 text-sm text-amber-900">
              <Icon className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden />
              <span>
                <span className="font-medium">{NOTE_LABELS[n.kind] ?? "Note"}:</span> {n.message}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
