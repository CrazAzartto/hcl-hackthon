// Owner: Monika (M9) — how answers were produced: language model vs extractive fallback.
// Plain HTML bars (one accent); each row is labelled, so colour never carries meaning alone.
import type { Metrics } from "../../api/types";
import { share } from "./format";

export function ModeSplit({ modes, compare }: { modes: Metrics["modes"]; compare: number }) {
  const total = modes.llm + modes.extractive;
  const rows = [
    { label: "LLM (citation-checked)", value: modes.llm },
    { label: "Extractive fallback", value: modes.extractive },
  ];
  return (
    <div className="space-y-4">
      {total === 0 ? (
        <p className="text-sm text-ink-muted">No answers yet.</p>
      ) : (
        <ul className="space-y-4">
          {rows.map((r) => (
            <li key={r.label}>
              <div className="flex items-baseline justify-between gap-2 text-sm">
                <span className="text-ink">{r.label}</span>
                <span className="tabular-nums text-ink-muted">
                  <span className="font-medium text-ink">{r.value}</span> · {share(r.value, total)}
                </span>
              </div>
              <div
                className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100"
                role="meter"
                aria-label={r.label}
                aria-valuemin={0}
                aria-valuemax={total}
                aria-valuenow={r.value}
              >
                <div className="h-full rounded-full bg-primary" style={{ width: `${(r.value / total) * 100}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="border-t border-border pt-3 text-xs text-ink-muted">
        Extractive answers quote the closest matching text when the language model is unavailable or its citations
        fail validation. Abstentions are not counted here. Document comparisons run:{" "}
        <span className="font-medium tabular-nums text-ink">{compare}</span>.
      </p>
    </div>
  );
}
