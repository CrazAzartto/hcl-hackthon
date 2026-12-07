// Collapsible "Retrieved passages" table: what retrieval found, in rank order (for transparency).
import { ChevronDown } from "lucide-react";
import clsx from "clsx";
import { useId, useState } from "react";
import type { Passage } from "../../api/types";
import { fromPassage, sourceLocation, type SourceRef } from "./source";

export function PassageList({ passages, onOpen }: { passages: Passage[]; onOpen: (s: SourceRef) => void }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  if (passages.length === 0) return null;
  const sorted = [...passages].sort((a, b) => a.rank - b.rank);

  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-1.5 rounded text-sm font-medium text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        <ChevronDown className={clsx("h-4 w-4 transition-transform", !open && "-rotate-90")} aria-hidden />
        Retrieved passages ({passages.length})
      </button>
      {open && (
        <div id={panelId} className="relative mt-3 overflow-x-auto rounded border border-border">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-slate-50 text-xs font-medium uppercase tracking-wide text-ink-muted">
              <tr>
                <th scope="col" className="w-12 px-3 py-2">Rank</th>
                <th scope="col" className="px-3 py-2">Document</th>
                <th scope="col" className="px-3 py-2">Location</th>
                <th scope="col" className="px-3 py-2 text-right">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {sorted.map((p) => {
                const s = fromPassage(p);
                return (
                  <tr key={p.chunk_id} className="transition-colors hover:bg-slate-50">
                    <td className="px-3 py-2 tabular-nums text-ink-muted">#{p.rank}</td>
                    <td className="px-3 py-2">
                      <button
                        type="button"
                        onClick={() => onOpen(s)}
                        className="font-medium text-ink hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                      >
                        {p.doc_title}
                      </button>
                    </td>
                    <td className="px-3 py-2 text-ink-muted">{sourceLocation(s)}</td>
                    <td className="px-3 py-2 text-right font-mono text-xs tabular-nums text-ink-muted">{p.score_rrf.toFixed(4)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
