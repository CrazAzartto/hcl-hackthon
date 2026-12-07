// Owner: Monika (M8) — right-side drawer that loads GET /queries/{id} for the selected row.
import { ApiError } from "../../api/client";
import { useQueryDetail } from "../../api/queries";
import { Drawer, ErrorState, Skeleton } from "../ui";
import { QueryDetailView } from "./QueryDetailView";

export function QueryDrawer({ queryId, onClose }: { queryId: number | null; onClose: () => void }) {
  const detail = useQueryDetail(queryId);

  return (
    <Drawer open={queryId !== null} onClose={onClose} title={queryId !== null ? `Query #${queryId}` : "Query"}>
      {detail.isPending ? (
        <div className="space-y-4" role="status" aria-label="Loading query">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-5 w-3/4" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
        </div>
      ) : detail.isError ? (
        detail.error instanceof ApiError && detail.error.status === 404 ? (
          <ErrorState title="This query no longer exists" />
        ) : (
          <ErrorState title="Couldn't load this query" error={detail.error} onRetry={() => detail.refetch()} />
        )
      ) : (
        <QueryDetailView key={detail.data.query_id} detail={detail.data} />
      )}
    </Drawer>
  );
}
