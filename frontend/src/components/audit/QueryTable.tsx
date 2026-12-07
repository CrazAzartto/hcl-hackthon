// Owner: Monika (M8) — the audit log table. Click a row (or its question) to open the full record.
import clsx from "clsx";
import type { AnswerMode, AnswerStatus, QueryListItem } from "../../api/types";
import { Skeleton } from "../ui";
import { formatDateTime } from "./format";
import { AnswerStatusBadge, ConfidenceCell, ModeCell, RatingIcon } from "./QueryBadges";

export function QueryTable({
  items,
  selectedId,
  onSelect,
}: {
  items: QueryListItem[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full min-w-[860px] text-left text-sm">
        <thead className="border-b border-border bg-slate-50 text-xs font-medium uppercase tracking-wide text-ink-muted">
          <tr>
            <th scope="col" className="w-36 px-4 py-3">Time</th>
            <th scope="col" className="w-24 px-4 py-3">User</th>
            <th scope="col" className="px-4 py-3">Question</th>
            <th scope="col" className="w-36 px-4 py-3">Status</th>
            <th scope="col" className="w-28 px-4 py-3">Mode</th>
            <th scope="col" className="w-24 px-4 py-3 text-right">Confidence</th>
            <th scope="col" className="w-20 px-4 py-3 text-center">Rating</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {items.map((q) => (
            <tr
              key={q.query_id}
              onClick={() => onSelect(q.query_id)}
              className={clsx(
                "cursor-pointer transition-colors",
                q.query_id === selectedId ? "bg-primary-soft/60" : "hover:bg-slate-50",
              )}
            >
              <td className="whitespace-nowrap px-4 py-3 tabular-nums text-ink-muted" title={formatDateTime(q.created_at)}>
                {formatDateTime(q.created_at, true)}
              </td>
              <td className="px-4 py-3 text-ink-muted">{q.user}</td>
              <td className="px-4 py-3">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelect(q.query_id);
                  }}
                  className="line-clamp-2 text-left font-medium text-ink hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                >
                  {q.question}
                </button>
              </td>
              <td className="px-4 py-3">
                <AnswerStatusBadge status={q.status as AnswerStatus | null} kind={q.status ? "ask" : "compare"} />
              </td>
              <td className="px-4 py-3">
                <ModeCell mode={q.answer_mode as AnswerMode | null} />
              </td>
              <td className="px-4 py-3 text-right">
                <ConfidenceCell value={q.confidence as number | null} />
              </td>
              <td className="px-4 py-3 text-center">
                <RatingIcon rating={q.rating} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function QueryTableSkeleton() {
  return (
    <div className="space-y-4 p-4" role="status" aria-label="Loading queries">
      {Array.from({ length: 8 }).map((_, i) => (
        <div key={i} className="flex items-center gap-4">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-4 w-14" />
          <Skeleton className="h-4 flex-1" />
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-5 w-16" />
          <Skeleton className="h-4 w-10" />
        </div>
      ))}
    </div>
  );
}
