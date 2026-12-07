// Owner: Monika (M7) — the comparison result: which documents, summary, change counts, filter and diff table.
import clsx from "clsx";
import { ArrowRight, CheckCircle2, Tag } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { ChangeKind, CompareDocRef, CompareResponse, DocStatus } from "../../api/types";
import { StatusBadge } from "../docs/DocBadges";
import { Badge, Button, Card, EmptyState, Skeleton } from "../ui";
import { CHANGE_LABEL, CHANGE_ORDER, CHANGE_TONE } from "./changeStyles";
import { CompareSummary } from "./CompareSummary";
import { DiffTable, rowDomId, type IndexedRow } from "./DiffTable";

export function CompareResult({
  response,
  topic,
  statusOf,
}: {
  response: CompareResponse;
  topic: string;
  /** Status of a document from /families, when known. */
  statusOf: (id: number) => DocStatus | undefined;
}) {
  const [onlyChanged, setOnlyChanged] = useState(true);
  const [highlighted, setHighlighted] = useState<number | null>(null);

  const all: IndexedRow[] = useMemo(() => response.rows.map((row, index) => ({ row, index })), [response]);
  const changed = all.filter((r) => r.row.change !== "same");
  const shown = onlyChanged ? changed : all;
  const counts = useMemo(() => {
    const c: Record<ChangeKind, number> = { same: 0, modified: 0, added: 0, removed: 0 };
    for (const r of response.rows) c[r.change] += 1;
    return c;
  }, [response]);

  function jumpTo(index: number) {
    if (response.rows[index]?.change === "same") setOnlyChanged(false);
    setHighlighted(index);
  }

  // Scroll after the row is rendered (it may have just been un-filtered), then fade the highlight.
  useEffect(() => {
    if (highlighted === null) return;
    const el = document.getElementById(rowDomId(highlighted));
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
    el?.focus({ preventScroll: true });
    const t = setTimeout(() => setHighlighted(null), 2500);
    return () => clearTimeout(t);
  }, [highlighted]);

  return (
    <div className="space-y-4">
      {/* Stacked A / B on narrow screens (an arrow left dangling at a line end reads badly), one row from lg up. */}
      <Card className="flex flex-col gap-3 px-5 py-4 lg:flex-row lg:flex-wrap lg:items-center lg:gap-x-4">
        <DocHeading side="A" doc={response.doc_a} status={statusOf(response.doc_a.id)} />
        <ArrowRight className="hidden h-4 w-4 shrink-0 text-ink-muted lg:block" aria-label="compared with" />
        <DocHeading side="B" doc={response.doc_b} status={statusOf(response.doc_b.id)} />
        {topic && (
          <Badge tone="neutral" className="self-start lg:ml-auto lg:self-auto">
            <Tag className="h-3 w-3" aria-hidden /> Topic: {topic}
          </Badge>
        )}
      </Card>

      {response.rows.length === 0 ? (
        <EmptyState
          title={topic ? "No sections match this topic" : "No sections to compare"}
          description={
            topic
              ? `Neither document has a section about "${topic}". Try a broader topic or clear it.`
              : "The documents have no extracted sections."
          }
        />
      ) : (
        <>
          <CompareSummary response={response} onJump={jumpTo} />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <ul className="flex flex-wrap items-center gap-2" aria-label="Changes by type">
              {CHANGE_ORDER.map((k) => (
                <li key={k}>
                  <Badge tone={CHANGE_TONE[k]} className="tabular-nums">
                    {CHANGE_LABEL[k]} <span className="font-semibold">{counts[k]}</span>
                  </Badge>
                </li>
              ))}
            </ul>
            <Toggle checked={onlyChanged} onChange={setOnlyChanged} label="Only changed sections" />
          </div>

          {shown.length === 0 ? (
            <EmptyState
              icon={CheckCircle2}
              title="No differences found"
              description="Every compared section has the same wording in both documents."
              action={
                <Button variant="secondary" onClick={() => setOnlyChanged(false)}>
                  Show all {all.length} sections
                </Button>
              }
            />
          ) : (
            <DiffTable rows={shown} docA={response.doc_a} docB={response.doc_b} highlighted={highlighted} />
          )}
        </>
      )}
    </div>
  );
}

function DocHeading({ side, doc, status }: { side: "A" | "B"; doc: CompareDocRef; status?: DocStatus }) {
  return (
    <div className="flex min-w-0 items-center gap-2">
      <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded bg-slate-100 text-xs font-semibold text-ink-muted">
        {side}
      </span>
      <span className="truncate text-base font-semibold text-ink">{doc.title}</span>
      <span className="font-mono text-sm text-ink-muted">{doc.version ? `v${doc.version}` : "no version"}</span>
      {status && <StatusBadge status={status} />}
    </div>
  );
}

function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="inline-flex items-center gap-2 rounded text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
    >
      <span
        aria-hidden
        className={clsx(
          "relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors",
          checked ? "bg-primary" : "bg-slate-300",
        )}
      >
        <span
          className={clsx(
            "inline-block h-4 w-4 rounded-full bg-white shadow-sm transition-transform",
            checked ? "translate-x-[18px]" : "translate-x-0.5",
          )}
        />
      </span>
      {label}
    </button>
  );
}

/** Same shape as the result while /compare runs. */
export function CompareSkeleton() {
  return (
    <div className="space-y-4" role="status" aria-label="Comparing documents">
      <Card className="flex items-center gap-4 px-5 py-4">
        <Skeleton className="h-6 w-48" />
        <Skeleton className="h-4 w-4" />
        <Skeleton className="h-6 w-48" />
      </Card>
      <Card className="space-y-2 px-5 py-4">
        <Skeleton className="mb-3 h-5 w-40" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
      </Card>
      <Card className="space-y-4 p-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="flex items-start gap-4">
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-5 w-20" />
            <div className="flex-1 space-y-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-2/3" />
            </div>
          </div>
        ))}
      </Card>
    </div>
  );
}
