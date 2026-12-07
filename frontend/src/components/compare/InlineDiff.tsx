// Owner: Monika (M7) — word-level diff: deleted text rose + strikethrough, inserted text emerald, equal plain.
import type { DiffOp } from "../../api/types";

export function InlineDiff({ ops }: { ops: DiffOp[] }) {
  if (ops.length === 0) return <span className="text-ink-muted">No text</span>;
  return (
    <p className="whitespace-pre-wrap break-words text-sm leading-6 text-ink">
      {ops.map((op, i) =>
        op.op === "delete" ? (
          <del key={i} className="rounded-sm bg-rose-50 px-0.5 text-rose-700 line-through decoration-rose-400">
            <span className="sr-only">[removed: </span>
            {op.text}
            <span className="sr-only">]</span>
          </del>
        ) : op.op === "insert" ? (
          <ins key={i} className="rounded-sm bg-emerald-50 px-0.5 text-emerald-800 no-underline">
            <span className="sr-only">[added: </span>
            {op.text}
            <span className="sr-only">]</span>
          </ins>
        ) : (
          <span key={i}>{op.text}</span>
        ),
      )}
    </p>
  );
}
