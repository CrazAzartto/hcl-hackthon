// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Compare page: pick two documents (grouped by family) → POST /compare → clause-level diff with a cited summary.
// The pair lives in the URL (?a=ID&b=ID&topic=...) so Library/Versions can deep-link and Back works.
import { useQuery } from "@tanstack/react-query";
import { FileText, GitCompare } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { useCompare } from "../api/compare";
import { listFamilies, queryKeys } from "../api/documents";
import type { CompareRequest } from "../api/types";
import { CompareForm, type CompareSelection } from "../components/compare/CompareForm";
import { CompareResult, CompareSkeleton } from "../components/compare/CompareResult";
import { flattenFamilies } from "../components/compare/DocPicker";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";

function toId(v: string | null): number | null {
  const n = Number(v);
  return v && Number.isInteger(n) && n > 0 ? n : null;
}

export default function ComparePage() {
  const [params, setParams] = useSearchParams();
  const urlA = toId(params.get("a"));
  const urlB = toId(params.get("b"));
  const urlTopic = (params.get("topic") ?? "").trim();

  const families = useQuery({ queryKey: queryKeys.families, queryFn: listFamilies });
  const [selection, setSelection] = useState<CompareSelection>({ a: urlA, b: urlB, topic: urlTopic });
  const [showErrors, setShowErrors] = useState(false);

  // Keep the pickers in step with the URL (deep links, Back/Forward).
  useEffect(() => {
    setSelection({ a: urlA, b: urlB, topic: urlTopic });
  }, [urlA, urlB, urlTopic]);

  const request: CompareRequest | null =
    urlA && urlB && urlA !== urlB ? { doc_a_id: urlA, doc_b_id: urlB, topic: urlTopic || null } : null;
  const compare = useCompare(request);

  function run(sel: CompareSelection) {
    setSelection(sel);
    if (sel.a === null || sel.b === null || sel.a === sel.b) {
      setShowErrors(true);
      return;
    }
    setShowErrors(false);
    const topic = sel.topic.trim();
    const same = sel.a === urlA && sel.b === urlB && topic === urlTopic;
    if (same) {
      if (compare.isError) compare.refetch();
      return;
    }
    setParams({ a: String(sel.a), b: String(sel.b), ...(topic ? { topic } : {}) });
  }

  const docs = flattenFamilies(families.data ?? []);
  const statusOf = (id: number) => docs.find((d) => d.id === id)?.status;

  return (
    <>
      <PageHeader
        title="Compare documents"
        description="See clause-level changes between two policy versions, or between two related policies."
      />

      <div className="space-y-6">
        {families.isPending ? (
          <Card className="grid gap-4 px-5 py-4 md:grid-cols-2" role="status" aria-label="Loading documents">
            {[0, 1].map((i) => (
              <div key={i} className="space-y-2">
                <Skeleton className="h-4 w-28" />
                <Skeleton className="h-9 w-full" />
              </div>
            ))}
          </Card>
        ) : families.isError ? (
          <ErrorState title="Couldn't load documents" error={families.error} onRetry={() => families.refetch()} />
        ) : families.data.length === 0 ? (
          <EmptyState icon={FileText} title="No documents to compare" description="Documents you can access will appear here once uploaded." />
        ) : (
          <CompareForm
            families={families.data}
            value={selection}
            onChange={setSelection}
            onSubmit={run}
            loading={compare.isFetching}
            showErrors={showErrors}
          />
        )}

        <section aria-live="polite" aria-busy={compare.isFetching}>
          {!request ? (
            urlA !== null && urlA === urlB ? null : (
              <EmptyState
                icon={GitCompare}
                title="Pick two documents to compare"
                description="Choose an older and a newer version of a policy (or two related policies). Use a topic to focus on one clause, for example “meal limit”."
              />
            )
          ) : compare.isFetching && !compare.data ? (
            <CompareSkeleton />
          ) : compare.isError ? (
            <CompareError error={compare.error} onRetry={() => compare.refetch()} />
          ) : compare.isFetching ? (
            <CompareSkeleton />
          ) : (
            compare.data && (
              <CompareResult key={compare.data.query_id} response={compare.data} topic={urlTopic} statusOf={statusOf} />
            )
          )}
        </section>
      </div>
    </>
  );
}

function CompareError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  if (error instanceof ApiError && error.status === 403) {
    return <ErrorState title="You don't have access to one of these documents" />;
  }
  if (error instanceof ApiError && error.status === 404) {
    return <ErrorState title="One of these documents no longer exists" />;
  }
  return <ErrorState title="Couldn't compare these documents" error={error} onRetry={onRetry} />;
}
