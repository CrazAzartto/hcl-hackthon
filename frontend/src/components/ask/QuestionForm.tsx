// Question box: Enter submits, Shift+Enter adds a new line. Example chips ask a sample question.
import clsx from "clsx";
import { ArrowUp } from "lucide-react";
import { forwardRef, type FormEvent, type KeyboardEvent } from "react";
import { Button } from "../ui";

export const MAX_QUESTION_LENGTH = 500;

export const EXAMPLE_QUESTIONS = [
  "When must travel expense claims be submitted?",
  "What is the daily meal limit on business travel?",
  "Are policy exceptions automatically approved?",
  "What's the limit?",
];

export const QuestionForm = forwardRef<
  HTMLTextAreaElement,
  {
    value: string;
    onChange: (v: string) => void;
    onSubmit: (q: string) => void;
    loading: boolean;
    showExamples: boolean;
  }
>(function QuestionForm({ value, onChange, onSubmit, loading, showExamples }, ref) {
  const trimmed = value.trim();
  const canSubmit = trimmed.length >= 3 && !loading;

  function submit(e?: FormEvent) {
    e?.preventDefault();
    if (canSubmit) onSubmit(trimmed);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <div>
      <form
        onSubmit={submit}
        className="rounded border border-border bg-surface shadow-sm transition-colors focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/30"
      >
        <label htmlFor="ask-question" className="sr-only">
          Your policy question
        </label>
        <textarea
          ref={ref}
          id="ask-question"
          rows={3}
          value={value}
          maxLength={MAX_QUESTION_LENGTH}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Ask about travel, expenses, leave, IT use... e.g. When must travel expense claims be submitted?"
          aria-describedby="ask-hint"
          className="block w-full resize-none rounded-t bg-transparent px-4 pt-3 text-base text-ink placeholder:text-slate-400 focus:outline-none"
        />
        <div className="flex items-center justify-between gap-3 px-3 pb-3 pt-1">
          <p id="ask-hint" className="text-xs text-ink-muted">
            <kbd className="font-sans font-medium">Enter</kbd> to ask ·{" "}
            <kbd className="font-sans font-medium">Shift + Enter</kbd> for a new line
            <span className={clsx("ml-2 tabular-nums", value.length > MAX_QUESTION_LENGTH * 0.9 ? "text-amber-700" : "hidden sm:inline")}>
              {value.length}/{MAX_QUESTION_LENGTH}
            </span>
          </p>
          <Button type="submit" loading={loading} disabled={!canSubmit}>
            {!loading && <ArrowUp className="h-4 w-4" aria-hidden />}
            {loading ? "Answering" : "Ask"}
          </Button>
        </div>
      </form>

      {showExamples && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-xs text-ink-muted">Try:</span>
          {EXAMPLE_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              disabled={loading}
              onClick={() => onSubmit(q)}
              className="rounded-full border border-border bg-surface px-3 py-1 text-xs text-ink-muted transition-colors hover:border-primary/40 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:cursor-not-allowed disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>
      )}
    </div>
  );
});
