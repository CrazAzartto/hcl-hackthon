// Right-side drawer showing the full source passage with the cited quote highlighted.
// Full text comes from GET /documents/{doc_id}/chunks (the /ask passages carry no text);
// if that fails or the chunk isn't found, the citation quote is shown instead.
// Accessibility: Esc closes, Tab stays inside the drawer, focus returns to the opener on close.
import { ExternalLink, FileText, X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useDocumentChunks } from "../../api/ask";
import { formatDate } from "../../lib/format";
import { Skeleton } from "../ui";
import { sourceLocation, type SourceRef } from "./source";

const FOCUSABLE = 'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])';

export function SourceDrawer({ source, onClose }: { source: SourceRef | null; onClose: () => void }) {
  const panelRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const open = source !== null;
  // Keep the latest onClose without re-running the open/close effect (which moves focus).
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onCloseRef.current();
        return;
      }
      if (e.key !== "Tab" || !panelRef.current) return;
      const items = Array.from(panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prevOverflow;
      opener?.focus?.();
    };
  }, [open]);

  if (!source) return null;

  return (
    <div className="fixed inset-0 z-40">
      <div className="absolute inset-0 bg-slate-900/20" onClick={onClose} aria-hidden />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="source-drawer-title"
        className="absolute right-0 top-0 flex h-full w-full max-w-lg flex-col border-l border-border bg-surface shadow-lg"
      >
        <div className="flex items-start justify-between gap-4 border-b border-border px-5 py-4">
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
              Source{source.marker ? ` ${source.marker}` : ""}
            </p>
            <h2 id="source-drawer-title" className="mt-0.5 truncate text-base font-semibold text-ink">
              {source.doc_title}
            </h2>
            <p className="mt-0.5 text-sm text-ink-muted">{sourceLocation(source)}</p>
          </div>
          <button
            ref={closeRef}
            onClick={onClose}
            aria-label="Close source panel"
            className="rounded p-1 text-ink-muted transition-colors hover:bg-slate-100 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          <dl className="mb-4 grid grid-cols-2 gap-3 text-sm">
            <Meta label="Version">{source.version ? `v${source.version}` : "Unknown"}</Meta>
            <Meta label="Effective">{formatDate(source.effective_date)}</Meta>
            <Meta label="Section">{source.section || "—"}</Meta>
            <Meta label="Page">{source.page ?? "— (no fixed pages)"}</Meta>
          </dl>
          {source.valid === false && (
            <p className="mb-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              The citation validator could not match this sentence to the passage. Treat it with caution.
            </p>
          )}
          <PassageText source={source} />
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-border px-5 py-3">
          <span className="text-xs text-ink-muted">Chunk #{source.chunk_id}</span>
          {source.doc_id !== undefined && (
            <Link
              to={`/documents/${source.doc_id}?chunk=${source.chunk_id}`}
              className="inline-flex h-8 items-center gap-1.5 rounded border border-border bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <FileText className="h-3.5 w-3.5" aria-hidden />
              Open document
              <ExternalLink className="h-3 w-3 text-ink-muted" aria-hidden />
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}

function Meta({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-0.5 font-medium text-ink">{children}</dd>
    </div>
  );
}

function PassageText({ source }: { source: SourceRef }) {
  const chunks = useDocumentChunks(source.doc_id);
  const chunk = chunks.data?.items.find((c) => c.chunk_id === source.chunk_id);

  if (source.doc_id !== undefined && chunks.isPending) {
    return (
      <div className="space-y-2" role="status" aria-label="Loading passage">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
      </div>
    );
  }

  if (chunk) {
    return (
      <>
        <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-ink-muted">Full passage</h3>
        <blockquote className="rounded border border-border bg-slate-50 p-4 text-sm leading-6 text-ink">
          <Highlighted text={chunk.text} quote={source.quote} />
        </blockquote>
      </>
    );
  }

  return (
    <>
      <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-ink-muted">Quoted text</h3>
      {source.quote ? (
        <blockquote className="rounded border border-border bg-slate-50 p-4 text-sm leading-6 text-ink">
          <mark className="rounded-sm bg-amber-100 px-0.5 text-ink">{source.quote}</mark>
        </blockquote>
      ) : (
        <p className="text-sm text-ink-muted">No passage text available.</p>
      )}
      <p className="mt-2 text-xs text-ink-muted">
        {chunks.isError
          ? "Couldn't load the full passage. Showing the quoted text only."
          : "Full passage text isn't available here. Open the document to read it in context."}
      </p>
    </>
  );
}

/** Wraps the first case-insensitive match of the quote in <mark>; falls back to plain text. */
function Highlighted({ text, quote }: { text: string; quote?: string }) {
  const needle = quote?.trim().replace(/[.…\s]+$/, "");
  const start = needle ? text.toLowerCase().indexOf(needle.toLowerCase()) : -1;
  if (!needle || start < 0) return <>{text}</>;
  const end = start + needle.length;
  return (
    <>
      {text.slice(0, start)}
      <mark className="rounded-sm bg-amber-100 px-0.5 text-ink">{text.slice(start, end)}</mark>
      {text.slice(end)}
    </>
  );
}
