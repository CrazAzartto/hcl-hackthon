// The full result for one question: flags, answer (or refusal), sources, passages, disclaimer, feedback.
import { Clock, TextQuote } from "lucide-react";
import { useMemo } from "react";
import type { AskResponse } from "../../api/types";
import { markerIds } from "../../lib/markers";
import { Card, Skeleton } from "../ui";
import { AbstainCard } from "./AbstainCard";
import { ConfidencePill, ModeChip } from "./AnswerBadges";
import { AnswerText } from "./AnswerText";
import { FeedbackBar } from "./FeedbackBar";
import { ConflictBanner, VersionNotesBanner } from "./FlagBanner";
import { PassageList } from "./PassageList";
import { SourceList } from "./SourceList";
import { fromCitation, type SourceRef } from "./source";

export function AnswerCard({
  question,
  response,
  onOpenSource,
  onUseQuestion,
  feedbackSent,
  onFeedbackSent,
}: {
  question: string;
  response: AskResponse;
  onOpenSource: (s: SourceRef) => void;
  onUseQuestion: (q: string) => void;
  feedbackSent: boolean;
  onFeedbackSent: () => void;
}) {
  const sources = useMemo(() => response.citations.map(fromCitation), [response]);
  const byMarker = useMemo(() => new Map(sources.map((s) => [s.marker ?? "", s])), [sources]);
  const abstained = response.status === "abstained";
  const restricted = response.abstain_reason === "restricted_only";
  // Only list sources the answer text actually cites (any marker form, see lib/markers), in marker order.
  const cited = useMemo(() => {
    const used = markerIds(response.answer);
    return sources.filter((s) => s.marker && used.includes(s.marker));
  }, [response, sources]);

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border px-5 py-4">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">Question</p>
          <p className="mt-0.5 break-words text-base font-medium text-ink">{question}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {!abstained && <ModeChip mode={response.answer_mode} />}
          {!abstained && <ConfidencePill value={response.confidence} />}
          {response.latency_ms !== undefined && (
            <span className="inline-flex items-center gap-1 text-xs tabular-nums text-ink-muted">
              <Clock className="h-3 w-3" aria-hidden />
              {(response.latency_ms / 1000).toFixed(1)} s
            </span>
          )}
        </div>
      </div>

      <div className="space-y-4 px-5 py-5">
        {response.status === "answered_with_conflict" && (
          <ConflictBanner conflicts={response.conflicts} sources={sources} onOpenSource={onOpenSource} />
        )}
        {!restricted && (
          <VersionNotesBanner notes={response.version_notes} hideConflictNotes={response.conflicts.length > 0} />
        )}

        {abstained ? (
          <AbstainCard response={response} onOpenSource={onOpenSource} onUseQuestion={onUseQuestion} />
        ) : (
          <>
            {response.answer_mode === "extractive" && (
              <p className="flex items-start gap-2 rounded border border-border bg-slate-50 px-3 py-2 text-sm text-ink-muted">
                <TextQuote className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                Closest matching text — not verified by the language model.
              </p>
            )}
            <AnswerText
              text={response.answer}
              sources={byMarker}
              onOpenSource={onOpenSource}
              className="text-base leading-7 text-ink"
            />
            {cited.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-medium text-ink">Sources</h3>
                <SourceList sources={cited} onOpen={onOpenSource} />
              </div>
            )}
          </>
        )}

        {!restricted && <PassageList passages={response.passages} onOpen={onOpenSource} />}

        {response.disclaimer && <p className="text-xs text-ink-muted">{response.disclaimer}</p>}
      </div>

      <div className="border-t border-border bg-slate-50/60 px-5 py-3">
        <FeedbackBar queryId={response.query_id} sent={feedbackSent} onSent={onFeedbackSent} />
      </div>
    </Card>
  );
}

/** Placeholder with the same shape as the answer card while /ask is running. */
export function AnswerSkeleton({ question }: { question: string }) {
  return (
    <Card role="status" aria-label="Finding an answer">
      <div className="border-b border-border px-5 py-4">
        <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">Question</p>
        <p className="mt-0.5 break-words text-base font-medium text-ink">{question}</p>
      </div>
      <div className="space-y-3 px-5 py-5">
        <p className="text-sm text-ink-muted">Searching policies and checking citations...</p>
        <div className="space-y-2 pt-1">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-11/12" />
          <Skeleton className="h-4 w-2/3" />
        </div>
        <div className="space-y-2 pt-3">
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
        </div>
      </div>
    </Card>
  );
}
