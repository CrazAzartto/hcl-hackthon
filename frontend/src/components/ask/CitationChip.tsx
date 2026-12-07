// Inline [S1] marker. Hover or focus shows where the quote comes from; click opens the source drawer.
import clsx from "clsx";
import { useId, useRef, useState } from "react";
import { sourceLocation, type SourceRef } from "./source";

export function CitationChip({
  marker,
  source,
  onOpen,
}: {
  marker: string;
  /** Undefined when the answer refers to a marker the backend didn't return. */
  source?: SourceRef;
  onOpen: (s: SourceRef) => void;
}) {
  const [align, setAlign] = useState<"center" | "left" | "right" | null>(null);
  const show = align !== null;
  const tipId = useId();
  const btnRef = useRef<HTMLButtonElement>(null);

  // Keep the 288 px tooltip inside the viewport when the chip sits near an edge.
  function open() {
    const r = btnRef.current?.getBoundingClientRect();
    if (!r) return setAlign("center");
    const mid = r.left + r.width / 2;
    setAlign(mid < 160 ? "left" : mid > window.innerWidth - 160 ? "right" : "center");
  }
  const close = () => setAlign(null);
  const invalid = !source || source.valid === false;

  const label = source
    ? `Source ${marker}: ${source.doc_title}, ${sourceLocation(source)}${invalid ? " (not verified)" : ""}`
    : `Source ${marker}: not found`;

  return (
    <span className="relative inline-block align-baseline" onMouseEnter={open} onMouseLeave={close}>
      <button
        ref={btnRef}
        type="button"
        aria-label={label}
        aria-describedby={show ? tipId : undefined}
        disabled={!source}
        onClick={() => source && onOpen(source)}
        onFocus={open}
        onBlur={close}
        onKeyDown={(e) => e.key === "Escape" && close()}
        className={clsx(
          "ml-0.5 inline-flex h-5 items-center rounded px-1.5 font-mono text-xs font-medium leading-none transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1",
          invalid
            ? "border border-dashed border-rose-300 bg-rose-50 text-rose-700 line-through decoration-rose-400 hover:bg-rose-100"
            : "bg-primary-soft text-primary-text hover:bg-indigo-100",
          !source && "cursor-not-allowed",
        )}
      >
        {marker}
      </button>
      {show && (
        <span
          id={tipId}
          role="tooltip"
          className={clsx(
            "pointer-events-none absolute bottom-full z-30 mb-2 w-72 rounded border border-border bg-surface p-3 text-left font-sans shadow-lg",
            align === "left" ? "left-0" : align === "right" ? "right-0" : "left-1/2 -translate-x-1/2",
          )}
        >
          {source ? (
            <>
              <span className="block text-sm font-semibold text-ink">{source.doc_title}</span>
              <span className="mt-0.5 block text-xs text-ink-muted">{sourceLocation(source)}</span>
              {source.quote && (
                <span className="mt-2 block border-l-2 border-primary/40 pl-2 text-xs italic leading-5 text-ink">
                  &ldquo;{source.quote}&rdquo;
                </span>
              )}
              {invalid && (
                <span className="mt-2 block text-xs font-medium text-rose-700">
                  This citation could not be verified against the passage.
                </span>
              )}
              <span className="mt-2 block text-xs text-ink-muted">Click to view the source passage</span>
            </>
          ) : (
            <span className="block text-xs text-rose-700">No source was returned for this marker.</span>
          )}
        </span>
      )}
    </span>
  );
}
