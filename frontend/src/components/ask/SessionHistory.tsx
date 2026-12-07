// Questions asked in this browser session (in memory only). Left rail on desktop, chips on mobile.
import clsx from "clsx";
import { Loader2 } from "lucide-react";
import type { AnswerStatus } from "../../api/types";

export interface HistoryItem {
  id: number;
  question: string;
  state: "pending" | "success" | "error";
  status?: AnswerStatus;
}

const dot: Record<AnswerStatus | "error", string> = {
  answered: "bg-success",
  answered_with_conflict: "bg-warning",
  abstained: "bg-slate-400",
  error: "bg-danger",
};
const statusText: Record<AnswerStatus | "error", string> = {
  answered: "Answered",
  answered_with_conflict: "Answered with conflict",
  abstained: "Not answered",
  error: "Failed",
};

export function SessionHistory({
  items,
  activeId,
  onSelect,
}: {
  items: HistoryItem[];
  activeId: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <nav aria-label="Questions this session">
      <h2 className="mb-2 px-2 text-xs font-medium uppercase tracking-wide text-ink-muted">This session</h2>
      {items.length === 0 ? (
        <p className="hidden px-2 text-sm text-ink-muted lg:block">Your questions will appear here.</p>
      ) : (
        <ul className="flex gap-2 overflow-x-auto pb-1 lg:flex-col lg:gap-0.5 lg:overflow-visible lg:pb-0">
          {items.map((item) => {
            const key = item.state === "error" ? "error" : item.status;
            const active = item.id === activeId;
            return (
              <li key={item.id} className="shrink-0 lg:shrink">
                <button
                  type="button"
                  onClick={() => onSelect(item.id)}
                  aria-current={active ? "true" : undefined}
                  className={clsx(
                    "flex w-full max-w-[16rem] items-start gap-2 rounded px-2 py-2 text-left text-sm transition-colors lg:max-w-none",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                    active ? "bg-primary-soft text-primary-text" : "border border-border bg-surface text-ink-muted hover:bg-slate-100 hover:text-ink lg:border-0 lg:bg-transparent",
                  )}
                >
                  {item.state === "pending" ? (
                    <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin" aria-hidden />
                  ) : (
                    <span aria-hidden className={clsx("mt-1.5 h-2 w-2 shrink-0 rounded-full", key && dot[key])} />
                  )}
                  <span className="line-clamp-2">{item.question}</span>
                  <span className="sr-only">
                    {item.state === "pending" ? " (answering)" : key ? ` (${statusText[key]})` : ""}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </nav>
  );
}
