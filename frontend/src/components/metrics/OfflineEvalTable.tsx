// Owner: Monika (M9) — offline evaluation results (eval/results/*.json via GET /metrics). Never invents values:
// a metric that was not measured shows an em dash.
import { FlaskConical } from "lucide-react";
import type { Metrics } from "../../api/types";
import { formatDateTime } from "../audit/format";
import { DASH, pct } from "./format";

type EvalKey = Exclude<keyof NonNullable<Metrics["offline_eval"]>, "run_at">;

const ROWS: { key: EvalKey; label: string; description: string; format?: "score" }[] = [
  { key: "recall_at_1", label: "Recall@1", description: "The right section is the top search result." },
  { key: "recall_at_5", label: "Recall@5", description: "The right section is in the top 5 search results." },
  { key: "mrr", label: "MRR", description: "How high the right section ranks on average (1.00 = always first).", format: "score" },
  { key: "citation_correctness", label: "Citation correctness", description: "The cited document and section match the expected source." },
  { key: "grounded_accuracy", label: "Grounded accuracy", description: "The answer contains every key fact of the hand-written reference answer." },
  { key: "abstention_precision", label: "Abstention precision", description: "When it refused to answer, refusing was the right call." },
  { key: "abstention_recall", label: "Abstention recall", description: "Of the questions it should refuse, the share it did refuse." },
  { key: "restricted_leak_rate", label: "Restricted leak rate", description: "Answers that exposed restricted content. Lower is better; target 0%." },
  { key: "current_version_rate", label: "Current version rate", description: "Answers that cite the current approved version, not a superseded one." },
];

export function OfflineEvalTable({ evalResults }: { evalResults: Metrics["offline_eval"] }) {
  // recall_at_1 is optional in the contract: hide its row when the backend does not send the field at all.
  const rows = ROWS.filter((r) => r.key !== "recall_at_1" || (evalResults && evalResults.recall_at_1 !== undefined));

  return (
    <div>
      {evalResults === null ? (
        <p className="flex items-center gap-2 border-b border-border bg-slate-50 px-5 py-3 text-sm text-ink-muted">
          <FlaskConical className="h-4 w-4 shrink-0" aria-hidden />
          No evaluation results yet. Run eval scripts to populate.
        </p>
      ) : (
        <p className="border-b border-border px-5 py-3 text-xs text-ink-muted">
          Last run {formatDateTime(evalResults.run_at)} on the labelled question set.
        </p>
      )}
      <div className="relative overflow-x-auto">
        <table className="w-full min-w-[560px] text-left text-sm">
          <thead className="border-b border-border bg-slate-50 text-xs font-medium uppercase tracking-wide text-ink-muted">
            <tr>
              <th scope="col" className="w-52 px-5 py-3">Metric</th>
              <th scope="col" className="w-24 px-5 py-3 text-right">Value</th>
              <th scope="col" className="px-5 py-3">What it means</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((r) => {
              const v = evalResults?.[r.key];
              const shown = v == null ? DASH : r.format === "score" ? v.toFixed(2) : pct(v);
              return (
                <tr key={r.key}>
                  <th scope="row" className="px-5 py-3 font-medium text-ink">
                    {r.label}
                  </th>
                  <td className="px-5 py-3 text-right font-mono tabular-nums text-ink">
                    {shown}
                    {v == null && <span className="sr-only"> (not measured)</span>}
                  </td>
                  <td className="px-5 py-3 text-ink-muted">{r.description}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
