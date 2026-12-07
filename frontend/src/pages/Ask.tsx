// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Ask page (M3, the hero screen): question → POST /ask → grounded answer with citations,
// or a clear refusal. Past questions of this session stay in memory in the left rail.
import clsx from "clsx";
import { MessageSquareText } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { useAsk } from "../api/ask";
import type { AskResponse } from "../api/types";
import { AnswerCard, AnswerSkeleton } from "../components/ask/AnswerCard";
import { QuestionForm } from "../components/ask/QuestionForm";
import { SessionHistory, type HistoryItem } from "../components/ask/SessionHistory";
import { SourceDrawer } from "../components/ask/SourceDrawer";
import type { SourceRef } from "../components/ask/source";
import { EmptyState, ErrorState, PageHeader } from "../components/ui";

interface Entry extends HistoryItem {
  response?: AskResponse;
  error?: unknown;
  feedbackSent?: boolean;
}

export default function AskPage() {
  const ask = useAsk();
  const [entries, setEntries] = useState<Entry[]>([]); // newest first
  const [activeId, setActiveId] = useState<number | null>(null);
  const [question, setQuestion] = useState("");
  const [source, setSource] = useState<SourceRef | null>(null);
  const nextId = useRef(1);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const loading = entries.some((e) => e.state === "pending");
  const active = entries.find((e) => e.id === activeId);

  const update = (id: number, patch: Partial<Entry>) =>
    setEntries((list) => list.map((e) => (e.id === id ? { ...e, ...patch } : e)));

  async function run(q: string, retryId?: number) {
    const id = retryId ?? nextId.current++;
    if (retryId) update(id, { state: "pending", error: undefined });
    else setEntries((list) => [{ id, question: q, state: "pending" }, ...list]);
    setActiveId(id);
    setQuestion("");
    try {
      const response = await ask.mutateAsync({ question: q, doc_ids: null });
      update(id, { state: "success", response, status: response.status });
    } catch (error) {
      update(id, { state: "error", error });
    }
  }

  const prefillQuestion = useCallback((q: string) => {
    setQuestion(q);
    window.scrollTo({ top: 0, behavior: "smooth" });
    inputRef.current?.focus();
  }, []);

  const closeSource = useCallback(() => setSource(null), []);

  return (
    <>
      <PageHeader
        title="Ask a policy question"
        description="Answers come only from approved policy documents you can access, with the exact section cited."
      />

      <div className="grid gap-6 lg:grid-cols-[220px_minmax(0,1fr)]">
        <aside className={clsx("lg:sticky lg:top-6 lg:self-start", entries.length === 0 && "hidden lg:block")}>
          <SessionHistory items={entries} activeId={activeId} onSelect={setActiveId} />
        </aside>

        <div className="min-w-0 space-y-6">
          <QuestionForm
            ref={inputRef}
            value={question}
            onChange={setQuestion}
            onSubmit={run}
            loading={loading}
            showExamples
          />

          <section aria-live="polite" aria-busy={active?.state === "pending"}>
            {!active ? (
              <EmptyState
                icon={MessageSquareText}
                title="Ask your first question"
                description="Every answer cites the policy, version and section it comes from. If the documents don't answer the question, PolicyLens says so instead of guessing."
              />
            ) : active.state === "pending" ? (
              <AnswerSkeleton question={active.question} />
            ) : active.state === "error" ? (
              <ErrorState
                title="Couldn't get an answer"
                error={active.error}
                onRetry={() => run(active.question, active.id)}
              />
            ) : (
              active.response && (
                <AnswerCard
                  key={active.id}
                  question={active.question}
                  response={active.response}
                  onOpenSource={setSource}
                  onUseQuestion={prefillQuestion}
                  feedbackSent={Boolean(active.feedbackSent)}
                  onFeedbackSent={() => update(active.id, { feedbackSent: true })}
                />
              )
            )}
          </section>
        </div>
      </div>

      <SourceDrawer source={source} onClose={closeSource} />
    </>
  );
}
