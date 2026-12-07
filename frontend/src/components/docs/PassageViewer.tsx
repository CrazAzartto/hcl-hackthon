// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Shows a document's chunks grouped by section. The chunk in `highlightId` (from ?chunk=ID,
// used by citation links) gets an indigo highlight and is scrolled into view.
import clsx from "clsx";
import { useEffect } from "react";
import type { Chunk } from "../../api/types";

/** Stable DOM id for a section heading, so the outline can scroll to it. */
export function sectionAnchorId(section: string): string {
  return `section-${section.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
}

/** Keeps chunk order but groups consecutive chunks that share a section. */
function groupBySection(chunks: Chunk[]) {
  const groups: { section: string; chunks: Chunk[] }[] = [];
  for (const c of chunks) {
    const last = groups[groups.length - 1];
    if (last && last.section === c.section) last.chunks.push(c);
    else groups.push({ section: c.section, chunks: [c] });
  }
  return groups;
}

export function PassageViewer({ chunks, highlightId }: { chunks: Chunk[]; highlightId: number | null }) {
  useEffect(() => {
    if (highlightId == null) return;
    // Wait a moment so layout settles, and jump instantly: on a full page load the browser's
    // own scroll handling cancels a smooth scroll.
    const t = setTimeout(() => {
      document.getElementById(`chunk-${highlightId}`)?.scrollIntoView({ block: "center" });
    }, 150);
    return () => clearTimeout(t);
  }, [highlightId, chunks]);

  return (
    <div className="space-y-8">
      {groupBySection(chunks).map((group) => (
        <section key={group.section} id={sectionAnchorId(group.section)} className="scroll-mt-6">
          <h2 className="mb-3 text-base font-semibold text-ink">{group.section}</h2>
          <div className="space-y-3">
            {group.chunks.map((c) => {
              const highlighted = c.chunk_id === highlightId;
              return (
                <article
                  key={c.chunk_id}
                  id={`chunk-${c.chunk_id}`}
                  aria-current={highlighted ? "true" : undefined}
                  className={clsx(
                    "rounded border-l-4 px-4 py-3 transition-colors",
                    highlighted ? "border-primary bg-primary-soft" : "border-transparent bg-slate-50",
                  )}
                >
                  <p className="whitespace-pre-line text-sm leading-6 text-ink">{c.text}</p>
                  <p className="mt-2 text-xs text-ink-muted">
                    {c.page_start != null ? `Page ${c.page_start}` : "No page numbers (DOCX/TXT)"}
                    <span className="mx-1.5">·</span>
                    <span className="font-mono">#{c.chunk_id}</span>
                    {highlighted && <span className="ml-2 font-medium text-primary-text">Cited passage</span>}
                  </p>
                </article>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
