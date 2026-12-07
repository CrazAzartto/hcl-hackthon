// Owner: Monika (M7) — one row per aligned section pair: section A | section B | change | inline diff.
import clsx from "clsx";
import type { CompareDocRef, CompareRow } from "../../api/types";
import { Badge, Card } from "../ui";
import { CHANGE_LABEL, CHANGE_TONE } from "./changeStyles";
import { InlineDiff } from "./InlineDiff";

export interface IndexedRow {
  row: CompareRow;
  index: number; // position in response.rows (stable id for marker links)
}

export const rowDomId = (index: number) => `compare-row-${index}`;

export function DiffTable({
  rows,
  docA,
  docB,
  highlighted,
}: {
  rows: IndexedRow[];
  docA: CompareDocRef;
  docB: CompareDocRef;
  highlighted: number | null;
}) {
  return (
    <Card className="relative overflow-x-auto">
      <table className="w-full min-w-[760px] table-fixed text-left text-sm">
        <caption className="sr-only">
          Section-by-section differences between {docA.title} {docA.version && `v${docA.version}`} and {docB.title}{" "}
          {docB.version && `v${docB.version}`}
        </caption>
        <thead className="border-b border-border bg-slate-50 text-xs font-medium uppercase tracking-wide text-ink-muted">
          <tr>
            <th scope="col" className="w-[18%] px-4 py-3">
              Section · A <span className="font-mono normal-case">{docA.version ? `v${docA.version}` : ""}</span>
            </th>
            <th scope="col" className="w-[18%] px-4 py-3">
              Section · B <span className="font-mono normal-case">{docB.version ? `v${docB.version}` : ""}</span>
            </th>
            <th scope="col" className="w-[14%] px-4 py-3">Change</th>
            <th scope="col" className="px-4 py-3">What changed</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map(({ row, index }) => (
            <tr
              key={index}
              id={rowDomId(index)}
              tabIndex={-1}
              className={clsx(
                "align-top transition-colors focus:outline-none",
                highlighted === index ? "bg-primary-soft/60" : "hover:bg-slate-50/60",
              )}
            >
              <td className="px-4 py-3">
                <SectionCell section={row.section_a} chunk={row.chunk_a} missing="Not in A" />
              </td>
              <td className="px-4 py-3">
                <SectionCell section={row.section_b} chunk={row.chunk_b} missing="Not in B" />
              </td>
              <td className="px-4 py-3">
                <Badge tone={CHANGE_TONE[row.change]}>{CHANGE_LABEL[row.change]}</Badge>
                {(row.change === "modified" || row.change === "same") && (
                  <p className="mt-1.5 text-xs tabular-nums text-ink-muted">{Math.round(row.similarity * 100)}% similar</p>
                )}
              </td>
              <td className="px-4 py-3">
                <InlineDiff ops={row.diff.length > 0 ? row.diff : fallbackOps(row)} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function SectionCell({ section, chunk, missing }: { section: string | null; chunk: number | null; missing: string }) {
  if (!section) return <span className="text-sm italic text-ink-muted">{missing}</span>;
  return (
    <>
      <span className="block break-words font-medium text-ink">§{section}</span>
      {chunk !== null && <span className="mt-0.5 block font-mono text-xs text-ink-muted">chunk #{chunk}</span>}
    </>
  );
}

/** If the backend sent no diff ops, show the raw text with the right colour for the change type. */
function fallbackOps(row: CompareRow) {
  if (row.change === "added") return [{ op: "insert" as const, text: row.text_b ?? "" }];
  if (row.change === "removed") return [{ op: "delete" as const, text: row.text_a ?? "" }];
  return [{ op: "equal" as const, text: row.text_b ?? row.text_a ?? "" }];
}

