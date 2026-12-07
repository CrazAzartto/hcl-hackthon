// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// /documents/:id — metadata header, section outline (left) and passages (right).
// ?chunk=ID highlights one passage; citation chips on the Ask page link here.
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertTriangle, ArrowLeft, FileQuestion, History, Lock } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { getDocument, listChunks } from "../api/documents";
import type { DocumentDetail } from "../api/types";
import { StatusBadge, VersionBadge, VisibilityBadge } from "../components/docs/DocBadges";
import { PassageViewer, sectionAnchorId } from "../components/docs/PassageViewer";
import { Card, EmptyState, ErrorState, Skeleton, SkeletonText } from "../components/ui";
import { formatDate } from "../lib/format";

export default function DocumentDetailPage() {
  const { id } = useParams();
  const docId = Number(id);
  const [searchParams] = useSearchParams();
  const chunkParam = Number(searchParams.get("chunk"));
  const highlightId = Number.isInteger(chunkParam) && chunkParam > 0 ? chunkParam : null;

  const validId = Number.isInteger(docId) && docId > 0;
  const doc = useQuery({ queryKey: ["document", docId], queryFn: () => getDocument(docId), enabled: validId });
  const chunks = useQuery({
    queryKey: ["document", docId, "chunks"],
    queryFn: () => listChunks(docId),
    enabled: validId && doc.isSuccess, // only once we know the user may see it
  });

  const status = doc.error instanceof ApiError ? doc.error.status : null;

  if (!validId || status === 404) {
    return (
      <PageShell>
        <EmptyState icon={FileQuestion} title="Document not found" description="It may have been deleted, or the link is wrong." action={<BackLink />} />
      </PageShell>
    );
  }
  if (status === 403) {
    return (
      <PageShell>
        <EmptyState
          icon={Lock}
          title="You don't have access to this document"
          description="It is restricted to auditors and admins."
          action={<BackLink />}
        />
      </PageShell>
    );
  }
  if (doc.isError) {
    return (
      <PageShell>
        <ErrorState title="Couldn't load the document" error={doc.error} onRetry={() => doc.refetch()} />
      </PageShell>
    );
  }
  if (doc.isPending) return <PageShell><LoadingDetail /></PageShell>;

  return (
    <PageShell>
      <DocHeader doc={doc.data} />
      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <SectionOutline doc={doc.data} />
        <Card className="p-5 md:p-6">
          {chunks.isPending ? (
            <SkeletonText lines={8} />
          ) : chunks.isError ? (
            <ErrorState title="Couldn't load passages" error={chunks.error} onRetry={() => chunks.refetch()} />
          ) : chunks.data.items.length === 0 ? (
            <EmptyState title="No passages" description="No text was extracted from this document." />
          ) : (
            <PassageViewer chunks={chunks.data.items} highlightId={highlightId} />
          )}
        </Card>
      </div>
    </PageShell>
  );
}

function PageShell({ children }: { children: ReactNode }) {
  return (
    <div>
      <Link to="/library" className="mb-4 inline-flex items-center gap-1 text-sm text-ink-muted hover:text-ink">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Library
      </Link>
      {children}
    </div>
  );
}

function BackLink() {
  return (
    <Link to="/library" className="text-sm font-medium text-primary hover:underline">
      Back to library
    </Link>
  );
}

function DocHeader({ doc }: { doc: DocumentDetail }) {
  const meta = [
    doc.family,
    `Effective ${formatDate(doc.effective_date)}`,
    doc.file_type.toUpperCase(),
    doc.page_count ? `${doc.page_count} pages` : null,
    `${doc.chunk_count} passages`,
  ].filter(Boolean);

  return (
    <div className="mb-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">{doc.title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <VersionBadge version={doc.version} />
            <StatusBadge status={doc.status} />
            <VisibilityBadge visibility={doc.visibility} />
          </div>
          <p className="mt-2 text-sm text-ink-muted">{meta.join(" · ")}</p>
        </div>
        <Link
          to={`/versions?family=${encodeURIComponent(doc.family)}`}
          className="inline-flex h-9 items-center gap-2 rounded border border-border bg-surface px-4 text-sm font-medium text-ink transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <History className="h-4 w-4" aria-hidden /> All versions
        </Link>
      </div>

      {doc.status === "superseded" && (
        <Banner>This version is superseded. Answers cite the current approved version instead.</Banner>
      )}
      {doc.ingest_warnings.map((w) => (
        <Banner key={w}>{w}</Banner>
      ))}
    </div>
  );
}

function Banner({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="flex items-start gap-2 rounded border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <p>{children}</p>
    </div>
  );
}

function SectionOutline({ doc }: { doc: DocumentDetail }) {
  const [active, setActive] = useState<string | null>(null);

  function goTo(section: string) {
    setActive(section);
    document.getElementById(sectionAnchorId(section))?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <nav aria-label="Sections" className="lg:sticky lg:top-6 lg:self-start">
      <p className="mb-2 text-xs font-medium uppercase tracking-wide text-ink-muted">Sections</p>
      {doc.sections.length === 0 ? (
        <p className="text-sm text-ink-muted">No sections detected.</p>
      ) : (
        <ul className="space-y-0.5">
          {doc.sections.map((s) => (
            <li key={s.section}>
              <button
                onClick={() => goTo(s.section)}
                className={clsx(
                  "flex w-full items-baseline justify-between gap-2 rounded px-3 py-1.5 text-left text-sm transition-colors",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                  active === s.section ? "bg-primary-soft text-primary-text" : "text-ink-muted hover:bg-slate-100 hover:text-ink",
                )}
              >
                <span>{s.section}</span>
                {s.page_start != null && <span className="shrink-0 text-xs tabular-nums">p.{s.page_start}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </nav>
  );
}

function LoadingDetail() {
  return (
    <div role="status" aria-label="Loading document">
      <Skeleton className="h-7 w-1/3" />
      <div className="mt-3 flex gap-2">
        <Skeleton className="h-5 w-12" />
        <Skeleton className="h-5 w-20" />
        <Skeleton className="h-5 w-20" />
      </div>
      <div className="mt-8 grid gap-6 lg:grid-cols-[240px_1fr]">
        <SkeletonText lines={5} />
        <Card className="p-6">
          <SkeletonText lines={8} />
        </Card>
      </div>
    </div>
  );
}
