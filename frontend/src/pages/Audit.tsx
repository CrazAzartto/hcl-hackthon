// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Audit log (auditor/admin): every logged question with status, mode, confidence and rating (GET /queries),
// filter chips, 20 per page, and a drawer with the full replayable record (GET /queries/{id}).
// Filter and page live in the URL (?filter=down&page=2) so a review view can be shared.
import { ClipboardList, SearchX } from "lucide-react";
import { useCallback, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AUDIT_PAGE_SIZE, useQueryList } from "../api/queries";
import { AUDIT_FILTERS, AuditFilters, type AuditFilterKey } from "../components/audit/AuditFilters";
import { Pagination } from "../components/audit/Pagination";
import { QueryDrawer } from "../components/audit/QueryDrawer";
import { QueryTable, QueryTableSkeleton } from "../components/audit/QueryTable";
import { Button, Card, EmptyState, ErrorState, PageHeader } from "../components/ui";

export default function AuditPage() {
  const [params, setParams] = useSearchParams();
  const filter = AUDIT_FILTERS.find((f) => f.key === params.get("filter")) ?? AUDIT_FILTERS[0];
  const page = Math.max(1, Number(params.get("page")) || 1);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const list = useQueryList({ status: filter.status, rating: filter.rating, page });
  const items = list.data?.items ?? [];
  const total = list.data?.total ?? 0;

  function update(next: { filter?: AuditFilterKey; page?: number }) {
    const f = next.filter ?? filter.key;
    const p = next.page ?? page;
    setParams({ ...(f !== "all" ? { filter: f } : {}), ...(p > 1 ? { page: String(p) } : {}) });
  }

  const closeDrawer = useCallback(() => setSelectedId(null), []);

  return (
    <>
      <PageHeader
        title="Audit log"
        description="Every question and comparison, with the exact passages used, so any answer can be reviewed and replayed."
      />

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <AuditFilters value={filter.key} onChange={(k) => update({ filter: k, page: 1 })} />
        {list.data && (
          <p className="text-sm tabular-nums text-ink-muted">
            {total} {total === 1 ? "query" : "queries"}
          </p>
        )}
      </div>

      {list.isPending ? (
        <Card>
          <QueryTableSkeleton />
        </Card>
      ) : list.isError ? (
        <ErrorState title="Couldn't load the audit log" error={list.error} onRetry={() => list.refetch()} />
      ) : items.length === 0 ? (
        filter.key === "all" && page === 1 ? (
          <EmptyState
            icon={ClipboardList}
            title="No queries logged yet"
            description="Questions asked on the Ask page and comparisons will appear here."
          />
        ) : (
          <EmptyState
            icon={SearchX}
            title={page > 1 ? "This page is empty" : `No queries match “${filter.label}”`}
            description="Try another filter."
            action={
              <Button variant="secondary" onClick={() => update({ filter: "all", page: 1 })}>
                Show all queries
              </Button>
            }
          />
        )
      ) : (
        <Card aria-busy={list.isFetching} className={list.isPlaceholderData ? "opacity-60 transition-opacity" : undefined}>
          <QueryTable items={items} selectedId={selectedId} onSelect={setSelectedId} />
          <Pagination
            page={page}
            pageSize={AUDIT_PAGE_SIZE}
            total={total}
            onPage={(p) => update({ page: p })}
            busy={list.isFetching}
          />
        </Card>
      )}

      <QueryDrawer queryId={selectedId} onClose={closeDrawer} />
    </>
  );
}
