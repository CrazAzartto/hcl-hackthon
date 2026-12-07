// Owner: Monika (M8) — everything logged for one query (GET /queries/{id}): who/when/model, the answer with its
// citation chips and flags, the retrieved passages (restricted ones masked) and a reproducibility record.
// Reuses the Ask page's AnswerText, CitationChip, FlagBanner and SourceList; citation clicks scroll to the
// passage inside this drawer instead of opening a second overlay.
import clsx from "clsx";
import { Check, Copy, Info, Lock, MessageSquare, TextQuote } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import type { AnswerMode, AnswerStatus, Citation, Passage, QueryDetail } from "../../api/types";
import { AnswerText } from "../ask/AnswerText";
import { ConflictBanner, VersionNotesBanner } from "../ask/FlagBanner";
import { SourceList } from "../ask/SourceList";
import { ABSTAIN_LABELS, ISSUE_OPTIONS, sourceLocation, type SourceRef } from "../ask/source";
import { Badge } from "../ui";
import { formatDateTime } from "./format";
import { AnswerStatusBadge, ConfidenceCell, ModeCell, RatingIcon } from "./QueryBadges";

const RESTRICTED = "[restricted passage]";
const GONE = "[passage no longer available]";
const isMasked = (text?: string | null) => text === RESTRICTED || text === GONE;

/** Logged passages may lack document fields when masked; the backend also adds used_in_answer. */
type AuditPassage = Partial<Passage> & Pick<Passage, "chunk_id" | "rank"> & { used_in_answer?: boolean };

const passageDomId = (chunkId: number) => `audit-passage-${chunkId}`;

function toSource(c: Citation): SourceRef {
  return {
    ...c,
    doc_title: c.doc_title ?? "Restricted document",
    version: c.version ?? null,
    section: c.section ?? "",
    page: c.page ?? null,
  };
}

export function QueryDetailView({ detail }: { detail: QueryDetail }) {
  const sources = useMemo(() => detail.citations.map(toSource), [detail]);
  const byMarker = useMemo(() => new Map(sources.map((s) => [s.marker ?? "", s])), [sources]);
  const passages = useMemo(() => [...(detail.passages as AuditPassage[])].sort((a, b) => a.rank - b.rank), [detail]);
  const [flash, setFlash] = useState<number | null>(null);

  const status = detail.status as AnswerStatus | null;
  const abstained = status === "abstained";
  const restrictedOnly = detail.abstain_reason === "restricted_only";
  const feedback = detail.feedback ?? [];

  function showPassage(s: SourceRef) {
    const el = document.getElementById(passageDomId(s.chunk_id));
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    setFlash(s.chunk_id);
  }

  useEffect(() => {
    if (flash === null) return;
    const t = setTimeout(() => setFlash(null), 2000);
    return () => clearTimeout(t);
  }, [flash]);

  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 rounded border border-border bg-slate-50 p-4 text-sm sm:grid-cols-3">
        <Meta label="User">{detail.user ?? "—"}</Meta>
        <Meta label="Time">{formatDateTime(detail.created_at)}</Meta>
        <Meta label="Kind">
          <span className="capitalize">{detail.kind ?? "ask"}</span>
        </Meta>
        <Meta label="Status">
          <AnswerStatusBadge status={status} kind={detail.kind} />
        </Meta>
        <Meta label="Mode">
          <ModeCell mode={detail.answer_mode as AnswerMode | null} />
        </Meta>
        <Meta label="Confidence">
          <ConfidenceCell value={detail.confidence as number | null} />
        </Meta>
        <Meta label="Model">
          <span className="break-words font-mono text-xs">{detail.model ?? "None (no LLM call)"}</span>
        </Meta>
        <Meta label="Latency">
          <span className="tabular-nums">
            {detail.latency_ms != null ? `${(detail.latency_ms / 1000).toFixed(2)} s` : "—"}
          </span>
        </Meta>
        <Meta label="Query ID">
          <span className="font-mono text-xs">#{detail.query_id}</span>
        </Meta>
      </dl>

      <Section title="Question">
        <p className="break-words text-base font-medium text-ink">{detail.question}</p>
      </Section>

      <Section title="Answer">
        <div className="space-y-3">
          {status === "answered_with_conflict" && (
            <ConflictBanner conflicts={detail.conflicts} sources={sources} onOpenSource={showPassage} />
          )}
          {!restrictedOnly && (
            <VersionNotesBanner notes={detail.version_notes} hideConflictNotes={detail.conflicts.length > 0} />
          )}
          {abstained ? (
            <AbstainSummary detail={detail} />
          ) : (
            <>
              {detail.answer_mode === "extractive" && (
                <p className="flex items-start gap-2 rounded border border-border bg-slate-50 px-3 py-2 text-sm text-ink-muted">
                  <TextQuote className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                  Closest matching text — not verified by the language model.
                </p>
              )}
              {detail.answer ? (
                <AnswerText
                  text={detail.answer}
                  sources={byMarker}
                  onOpenSource={showPassage}
                  className="text-sm leading-6 text-ink"
                />
              ) : (
                <p className="text-sm text-ink-muted">No answer text was logged.</p>
              )}
            </>
          )}
        </div>
      </Section>

      <Section title={`Citations (${sources.length})`}>
        {sources.length === 0 ? (
          <p className="text-sm text-ink-muted">No citations.</p>
        ) : (
          <SourceList sources={sources} onOpen={showPassage} />
        )}
      </Section>

      <Section title={`Retrieved passages (${passages.length})`}>
        {passages.length === 0 ? (
          <p className="text-sm text-ink-muted">No passages were logged for this query.</p>
        ) : (
          <ol className="space-y-2">
            {passages.map((p) => (
              <PassageItem key={`${p.chunk_id}-${p.rank}`} passage={p} flash={flash === p.chunk_id} />
            ))}
          </ol>
        )}
      </Section>

      <Section title="Reproducibility">
        <Reproducibility detail={detail} passages={passages} />
      </Section>

      <Section title={`Feedback (${feedback.length})`}>
        {feedback.length === 0 ? (
          <p className="flex items-center gap-2 text-sm text-ink-muted">
            <MessageSquare className="h-4 w-4" aria-hidden /> No feedback yet.
          </p>
        ) : (
          <ul className="divide-y divide-border rounded border border-border">
            {feedback.map((f, i) => (
              <li key={f.feedback_id ?? i} className="flex items-start gap-3 px-3 py-2.5">
                <span className="mt-0.5">
                  <RatingIcon rating={f.rating} />
                </span>
                <div className="min-w-0 flex-1 text-sm">
                  <p className="text-ink">
                    <span className="font-medium">{f.user ?? "Unknown user"}</span>
                    <span className="text-ink-muted"> · {formatDateTime(f.created_at)}</span>
                  </p>
                  {f.issue && (
                    <Badge tone="danger" className="mt-1">
                      {ISSUE_OPTIONS.find((o) => o.value === f.issue)?.label ?? f.issue}
                    </Badge>
                  )}
                  {f.comment && <p className="mt-1 break-words text-ink-muted">&ldquo;{f.comment}&rdquo;</p>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}

function AbstainSummary({ detail }: { detail: QueryDetail }) {
  const reason = detail.abstain_reason ? ABSTAIN_LABELS[detail.abstain_reason] : "No reliable answer";
  const Icon = detail.abstain_reason === "restricted_only" ? Lock : Info;
  return (
    <div className="flex items-start gap-3 rounded border border-slate-200 bg-slate-50 p-4">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden />
      <div className="min-w-0 space-y-2 text-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">Not answered · {reason}</p>
        <p className="font-medium text-ink">{detail.answer || "The system declined to answer."}</p>
        {detail.missing_evidence && (
          <p className="text-ink-muted">
            <span className="font-medium text-ink">What is missing: </span>
            {detail.missing_evidence}
          </p>
        )}
        {detail.clarifying_question && (
          <p className="text-ink-muted">
            <span className="font-medium text-ink">Suggested question: </span>
            {detail.clarifying_question}
          </p>
        )}
      </div>
    </div>
  );
}

function PassageItem({ passage: p, flash }: { passage: AuditPassage; flash: boolean }) {
  const masked = isMasked(p.text) || !p.doc_title;
  return (
    <li
      id={passageDomId(p.chunk_id)}
      className={clsx(
        "rounded border p-3 transition-colors",
        flash ? "border-primary bg-primary-soft/60" : masked ? "border-slate-200 bg-slate-50" : "border-border bg-surface",
      )}
    >
      <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
        <span className="font-medium tabular-nums">#{p.rank}</span>
        {masked ? (
          <span className="inline-flex items-center gap-1 font-medium text-ink">
            <Lock className="h-3 w-3" aria-hidden /> {p.text === GONE ? "Passage no longer available" : "Restricted passage"}
          </span>
        ) : (
          <>
            <span className="font-medium text-ink">{p.doc_title}</span>
            <span>{sourceLocation({ version: p.version ?? null, section: p.section ?? "", page: p.page_start ?? null })}</span>
          </>
        )}
        {p.used_in_answer && <Badge tone="primary">Used in answer</Badge>}
        <span className="ml-auto font-mono tabular-nums">chunk #{p.chunk_id}</span>
      </div>
      {masked ? (
        <p className="mt-1.5 text-sm text-ink-muted">
          {p.text === GONE
            ? "The chunk was deleted after this query was logged."
            : "From a document you are not allowed to see. Its title and text are hidden; the chunk id is kept for replay."}
        </p>
      ) : p.text ? (
        <p className="mt-1.5 whitespace-pre-wrap break-words text-sm leading-6 text-ink">{p.text}</p>
      ) : (
        <p className="mt-1.5 text-sm text-ink-muted">Passage text is not included in this record.</p>
      )}
    </li>
  );
}

function Reproducibility({ detail, passages }: { detail: QueryDetail; passages: AuditPassage[] }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    const record = {
      query_id: detail.query_id,
      model: detail.model ?? null,
      passages: passages.map((p) => ({ rank: p.rank, chunk_id: p.chunk_id, doc_id: p.doc_id ?? null, version: p.version ?? null })),
    };
    try {
      await navigator.clipboard.writeText(JSON.stringify(record, null, 2));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard blocked: the table below is still visible */
    }
  }

  return (
    <div className="space-y-2">
      <p className="text-sm text-ink-muted">
        Each chunk id points to the exact stored text and document version, so a reviewer can replay this answer.
      </p>
      {passages.length > 0 && (
        <div className="overflow-hidden rounded border border-border">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-slate-50 font-medium uppercase tracking-wide text-ink-muted">
              <tr>
                <th scope="col" className="w-14 px-3 py-2">Rank</th>
                <th scope="col" className="px-3 py-2">Document · version</th>
                <th scope="col" className="w-20 px-3 py-2 text-right">Chunk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {passages.map((p) => (
                <tr key={`${p.chunk_id}-${p.rank}`}>
                  <td className="px-3 py-2 tabular-nums text-ink-muted">#{p.rank}</td>
                  <td className="px-3 py-2 text-ink">
                    {p.doc_title && !isMasked(p.text) ? (
                      <>
                        {p.doc_title}{" "}
                        <span className="font-mono text-ink-muted">{p.version ? `v${p.version}` : "no version"}</span>
                        {p.doc_id != null && <span className="text-ink-muted"> · doc #{p.doc_id}</span>}
                      </>
                    ) : (
                      <span className="text-ink-muted">Restricted document</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums text-ink">#{p.chunk_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <button
        type="button"
        onClick={copy}
        className="inline-flex h-8 items-center gap-1.5 rounded border border-border bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        {copied ? <Check className="h-3.5 w-3.5 text-success" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
        {copied ? "Copied" : "Copy replay record (JSON)"}
      </button>
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-ink-muted">{title}</h3>
      {children}
    </section>
  );
}

function Meta({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-ink">{children}</dd>
    </div>
  );
}
