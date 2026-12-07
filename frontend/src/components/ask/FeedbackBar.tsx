// Thumbs up/down on an answer → POST /queries/{id}/feedback. Thumbs down asks what went wrong.
import clsx from "clsx";
import { CircleCheck, ThumbsDown, ThumbsUp } from "lucide-react";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { useFeedback } from "../../api/ask";
import { errorMessage } from "../../api/client";
import type { FeedbackIssue, FeedbackRequest, Rating } from "../../api/types";
import { Button, Select } from "../ui";
import { fieldClass } from "../ui/fieldStyles";
import { ISSUE_OPTIONS } from "./source";

export function FeedbackBar({
  queryId,
  sent,
  onSent,
}: {
  queryId: number;
  /** Already sent for this answer (kept by the page so it survives switching history items). */
  sent: boolean;
  onSent: () => void;
}) {
  const feedback = useFeedback(queryId);
  const [rating, setRating] = useState<Rating | null>(null);
  const [issue, setIssue] = useState<FeedbackIssue>("wrong");
  const [comment, setComment] = useState("");
  const commentId = useId();

  function submit(body: FeedbackRequest) {
    feedback.mutate(body, { onSuccess: onSent });
  }

  function choose(r: Rating) {
    setRating(r);
    feedback.reset();
    if (r === "up") submit({ rating: "up" });
  }

  function onSubmitDown(e: FormEvent) {
    e.preventDefault();
    submit({ rating: "down", issue, comment: comment.trim() || null });
  }

  if (sent || feedback.isSuccess) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-ink-muted">
        <CircleCheck className="h-4 w-4 text-success" aria-hidden />
        Thanks for the feedback. It helps reviewers improve answers.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm text-ink-muted">Was this helpful?</span>
        <RateButton active={rating === "up"} label="Helpful" onClick={() => choose("up")} disabled={feedback.isPending}>
          <ThumbsUp className="h-4 w-4" aria-hidden />
        </RateButton>
        <RateButton active={rating === "down"} label="Not helpful" onClick={() => choose("down")} disabled={feedback.isPending}>
          <ThumbsDown className="h-4 w-4" aria-hidden />
        </RateButton>
        {feedback.isPending && rating === "up" && <span className="text-xs text-ink-muted">Sending...</span>}
      </div>

      {rating === "down" && (
        <form onSubmit={onSubmitDown} className="grid gap-3 rounded border border-border bg-slate-50 p-3 sm:grid-cols-[220px_1fr]">
          <Select
            label="What went wrong?"
            options={ISSUE_OPTIONS}
            value={issue}
            onChange={(e) => setIssue(e.target.value as FeedbackIssue)}
          />
          <div className="space-y-1.5">
            <label htmlFor={commentId} className="block text-sm font-medium text-ink">
              Comment <span className="font-normal text-ink-muted">(optional)</span>
            </label>
            <textarea
              id={commentId}
              rows={2}
              maxLength={500}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="e.g. cites v1.0 instead of v2.0"
              className={clsx(fieldClass, "h-auto border-border py-2")}
            />
          </div>
          <div className="flex items-center gap-2 sm:col-span-2">
            <Button type="submit" size="sm" loading={feedback.isPending}>
              Send feedback
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setRating(null)} disabled={feedback.isPending}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {feedback.isError && (
        <p role="alert" className="text-sm text-danger">
          Couldn't send feedback: {errorMessage(feedback.error)}{" "}
          <button
            type="button"
            onClick={() => feedback.variables && submit(feedback.variables)}
            className="font-medium underline underline-offset-2 hover:text-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            Try again
          </button>
        </p>
      )}
    </div>
  );
}

function RateButton({
  active,
  label,
  onClick,
  disabled,
  children,
}: {
  active: boolean;
  label: string;
  onClick: () => void;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      onClick={onClick}
      disabled={disabled}
      className={clsx(
        "inline-flex h-8 w-8 items-center justify-center rounded border transition-colors",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1",
        "disabled:cursor-not-allowed disabled:opacity-50",
        active ? "border-primary bg-primary-soft text-primary-text" : "border-border bg-surface text-ink-muted hover:bg-slate-50 hover:text-ink",
      )}
    >
      {children}
    </button>
  );
}
