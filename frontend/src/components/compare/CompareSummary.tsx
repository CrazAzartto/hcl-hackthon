// Owner: Monika (M7) — summary of the differences with [A1]/[B1] markers rendered as chips.
// Hover/focus shows which document and section a marker points to; click jumps to that row.
// The rule-based summary is one long "a; b; c" sentence, so it is shown as a short list of changes
// (first few visible, the rest behind "Show all"). LLM prose is clamped with a "Show more" toggle.
import clsx from "clsx";
import { ChevronDown, ListChecks, Sparkles } from "lucide-react";
import { Fragment, useId, useState } from "react";
import type { CompareResponse } from "../../api/types";
import { splitMarkers } from "../../lib/markers";
import { Badge, Card } from "../ui";
import { MARKER_LETTERS, resolveMarker, type MarkerTarget } from "./markers";

const VISIBLE_ITEMS = 4;
const LONG_PROSE = 320; // characters; longer LLM summaries start clamped

/** A piece that starts a new change phrase ("§3 Booking modified: …", "§7 Travel Advances added", "and 1 more …"). */
const PHRASE_START = /^(?:and \d+ more changed sections?|[^'"]{1,80}? (?:modified(?::|\.?$)|added\.?$|removed\.?$))/;

/**
 * Splits the rule summary "A modified: x; §2 B added; and 1 more changed section." into its phrases.
 * A "; " inside a quoted fragment does not start a phrase, so that piece is glued back to the previous one.
 */
function splitPhrases(summary: string): { items: string[]; more?: string } {
  const pieces = summary.trim().replace(/\.$/, "").split(/;\s+/);
  const items: string[] = [];
  for (const piece of pieces) {
    if (items.length === 0 || PHRASE_START.test(piece)) items.push(piece);
    else items[items.length - 1] += `; ${piece}`;
  }
  const last = items[items.length - 1];
  if (items.length > 1 && /^and \d+ more/.test(last)) {
    items.pop();
    return { items, more: last.charAt(0).toUpperCase() + last.slice(1) + "." };
  }
  return { items };
}

export function CompareSummary({
  response,
  onJump,
}: {
  response: CompareResponse;
  onJump: (rowIndex: number) => void;
}) {
  const llm = response.summary_mode === "llm";
  const { items, more } = splitPhrases(response.summary);
  const asList = !llm && items.length > 1;

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-3">
        <h2 className="text-base font-semibold text-ink">Summary of changes</h2>
        {llm ? (
          <Badge tone="primary">
            <Sparkles className="h-3 w-3" aria-hidden /> LLM
          </Badge>
        ) : (
          <Badge tone="neutral">
            <ListChecks className="h-3 w-3" aria-hidden /> Rule-based
          </Badge>
        )}
      </div>
      <div className="px-5 py-4">
        {asList ? (
          <ChangeList items={items} more={more} response={response} onJump={onJump} />
        ) : (
          <Prose text={response.summary} response={response} onJump={onJump} />
        )}
        <p className="mt-3 text-xs text-ink-muted">
          {llm
            ? "Written by the language model from the rows below. Markers point to the section they come from."
            : "Generated from the diff rows below (the language model was not used)."}
        </p>
      </div>
    </Card>
  );
}

function ChangeList({
  items,
  more,
  response,
  onJump,
}: {
  items: string[];
  more?: string;
  response: CompareResponse;
  onJump: (rowIndex: number) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const listId = useId();
  const hidden = items.length - VISIBLE_ITEMS;
  const shown = expanded || hidden <= 0 ? items : items.slice(0, VISIBLE_ITEMS);

  return (
    <div>
      <ul id={listId} className="space-y-2">
        {shown.map((item, i) => {
          // "§4 Claims modified: '30' → '15', …" → section phrase in medium weight, the detail after it.
          const colon = item.indexOf(": ");
          const head = colon > 0 ? item.slice(0, colon) : item;
          const detail = colon > 0 ? item.slice(colon + 2) : "";
          return (
            <li key={i} className="flex gap-2.5 text-sm leading-6 text-ink">
              <span aria-hidden className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-slate-300" />
              <span className="min-w-0 break-words">
                <span className="font-medium">
                  <MarkedText text={head} response={response} onJump={onJump} />
                </span>
                {detail && (
                  <span className="text-ink-muted">
                    : <MarkedText text={detail} response={response} onJump={onJump} />
                  </span>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      {/* "And N more changed sections" only makes sense once every listed change is visible. */}
      {more && shown.length === items.length && <p className="mt-2 pl-4 text-sm text-ink-muted">{more}</p>}
      {hidden > 0 && (
        <div className="mt-2 pl-4">
          <ToggleLink
            expanded={expanded}
            controls={listId}
            onClick={() => setExpanded((e) => !e)}
            label={expanded ? "Show fewer" : `Show all ${items.length} changes`}
          />
        </div>
      )}
    </div>
  );
}

function Prose({ text, response, onJump }: { text: string; response: CompareResponse; onJump: (rowIndex: number) => void }) {
  const [expanded, setExpanded] = useState(false);
  const id = useId();
  const long = text.length > LONG_PROSE;
  return (
    <div>
      <p id={id} className={clsx("max-w-prose text-sm leading-7 text-ink", long && !expanded && "line-clamp-3")}>
        <MarkedText text={text} response={response} onJump={onJump} />
      </p>
      {long && (
        <div className="mt-1">
          <ToggleLink
            expanded={expanded}
            controls={id}
            onClick={() => setExpanded((e) => !e)}
            label={expanded ? "Show less" : "Show more"}
          />
        </div>
      )}
    </div>
  );
}

function ToggleLink({
  expanded,
  controls,
  onClick,
  label,
}: {
  expanded: boolean;
  controls: string;
  onClick: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      aria-expanded={expanded}
      aria-controls={controls}
      onClick={onClick}
      className="inline-flex items-center gap-1 rounded text-sm font-medium text-primary-text hover:text-primary-hover hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
    >
      {label}
      <ChevronDown className={clsx("h-4 w-4 transition-transform", expanded && "rotate-180")} aria-hidden />
    </button>
  );
}

/** Text with tolerant [A1] / [B2] / [ A1, B1 ] markers turned into chips. */
function MarkedText({ text, response, onJump }: { text: string; response: CompareResponse; onJump: (rowIndex: number) => void }) {
  return (
    <>
      {splitMarkers(text, MARKER_LETTERS).map((part, i) =>
        part.kind === "markers" ? (
          <span key={i} className="ml-1 whitespace-nowrap">
            {part.ids.map((id, j) => (
              <Fragment key={id}>
                {j > 0 && " "}
                <MarkerChip marker={id} target={resolveMarker(id, response.rows)} response={response} onJump={onJump} />
              </Fragment>
            ))}
          </span>
        ) : (
          <Fragment key={i}>{part.text}</Fragment>
        ),
      )}
    </>
  );
}

function MarkerChip({
  marker,
  target,
  response,
  onJump,
}: {
  marker: string;
  target?: MarkerTarget;
  response: CompareResponse;
  onJump: (rowIndex: number) => void;
}) {
  const doc = target?.side === "A" ? response.doc_a : response.doc_b;
  const section = target ? (target.side === "A" ? target.row.section_a : target.row.section_b) : null;
  const where = target
    ? `Document ${target.side} · ${doc.title}${doc.version ? ` v${doc.version}` : ""}${section ? ` · §${section}` : ""}`
    : "Not found in the rows below";

  return (
    <span className="group relative inline-block align-baseline">
      <button
        type="button"
        disabled={!target}
        onClick={() => target && onJump(target.rowIndex)}
        aria-label={`Marker ${marker}: ${where}`}
        className={clsx(
          "inline-flex h-5 items-center rounded px-1.5 font-mono text-xs font-medium leading-none transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1",
          target
            ? "bg-primary-soft text-primary-text hover:bg-indigo-100"
            : "cursor-not-allowed border border-dashed border-rose-300 bg-rose-50 text-rose-700",
        )}
      >
        {marker}
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 hidden w-64 -translate-x-1/2 rounded border border-border bg-surface px-3 py-2 text-left text-xs leading-5 text-ink shadow-lg group-focus-within:block group-hover:block"
      >
        {where}
        {target && <span className="block text-ink-muted">Click to jump to this row</span>}
      </span>
    </span>
  );
}
