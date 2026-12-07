// Shown when the system declines to answer (status "abstained"). A refusal is a correct outcome,
// so the card is calm (slate + info icon), says why, what is missing, and how to rephrase.
import { CornerDownLeft, Info, Lock } from "lucide-react";
import type { AskResponse } from "../../api/types";
import { SourceList } from "./SourceList";
import { ABSTAIN_LABELS, fromCitation, type SourceRef } from "./source";

export function AbstainCard({
  response,
  onOpenSource,
  onUseQuestion,
}: {
  response: AskResponse;
  onOpenSource: (s: SourceRef) => void;
  onUseQuestion: (q: string) => void;
}) {
  // Restricted: say nothing about which documents matched (no titles, no text).
  if (response.abstain_reason === "restricted_only") {
    return (
      <div className="flex items-start gap-3 rounded border border-slate-200 bg-slate-50 p-5">
        <Lock className="mt-0.5 h-5 w-5 shrink-0 text-slate-500" aria-hidden />
        <div>
          <h2 className="text-base font-semibold text-ink">I can't answer from documents available to you.</h2>
          <p className="mt-1 text-sm text-ink-muted">If you think you should have access, contact your HR or policy team.</p>
        </div>
      </div>
    );
  }

  const reason = response.abstain_reason ? ABSTAIN_LABELS[response.abstain_reason] : "No reliable answer";
  const partial = response.citations.map(fromCitation);

  return (
    <div className="rounded border border-slate-200 bg-slate-50 p-5">
      <div className="flex items-start gap-3">
        <Info className="mt-0.5 h-5 w-5 shrink-0 text-slate-500" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">Not answered · {reason}</p>
          <h2 className="mt-1 text-base font-semibold text-ink">{response.answer}</h2>

          {response.missing_evidence && (
            <div className="mt-4">
              <h3 className="text-sm font-medium text-ink">What's missing</h3>
              <p className="mt-0.5 text-sm text-ink-muted">{response.missing_evidence}</p>
            </div>
          )}

          {response.clarifying_question && (
            <div className="mt-4">
              <h3 className="text-sm font-medium text-ink">Try asking</h3>
              <button
                type="button"
                onClick={() => onUseQuestion(response.clarifying_question!)}
                className="mt-1 inline-flex max-w-full items-start gap-2 rounded border border-border bg-surface px-3 py-2 text-left text-sm text-ink transition-colors hover:border-primary/40 hover:bg-primary-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              >
                <span>{response.clarifying_question}</span>
                <CornerDownLeft className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden />
                <span className="sr-only">Use this question</span>
              </button>
            </div>
          )}

          {partial.length > 0 && (
            <div className="mt-4">
              <h3 className="mb-2 text-sm font-medium text-ink">Closest related passages</h3>
              <SourceList sources={partial} onOpen={onOpenSource} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
