// Owner: Monika (M7) — maps a summary marker like "A1" / "B3" to a diff row.
// Numbering follows backend/app/services/compare.py (build_messages): the evidence is the list of CHANGED rows
// (change !== "same") in response order, and [A#] / [B#] are row #'s text in document A / B. So "A3" and "B3"
// both point to the 3rd changed row.
import type { CompareRow } from "../../api/types";

export interface MarkerTarget {
  side: "A" | "B";
  rowIndex: number; // index in response.rows
  row: CompareRow;
}

/** Marker letters for lib/markers splitMarkers(): "[A1]", "[ B2 ]", "[A1, B1]" are all recognised. */
export const MARKER_LETTERS = "AB";

export function resolveMarker(marker: string, rows: CompareRow[]): MarkerTarget | undefined {
  const m = /^([AB])(\d+)$/.exec(marker);
  if (!m) return undefined;
  const changed = rows.map((row, rowIndex) => ({ row, rowIndex })).filter((x) => x.row.change !== "same");
  const hit = changed[Number(m[2]) - 1];
  return hit && { side: m[1] as "A" | "B", ...hit };
}
