// Tolerant parser for bracketed source markers in model-written text.
// LLM output is not always "[S1]": we also see "[ S1 ]", "[s1]", "[S1, S4]", "[S1; S3]", "[S1, 4]" and "[S1][S3]".
// Every form is split into plain text and marker groups, so callers render each id as the same chip.

export type MarkerPart = { kind: "text"; text: string } | { kind: "markers"; ids: string[] };

/** Builds the group pattern for the given marker letters, e.g. "S" → [S1], "AB" → [A1] / [B2]. */
function groupPattern(letters: string): RegExp {
  const id = `[${letters}]\\s*\\d+`;
  return new RegExp(`\\[\\s*${id}(?:\\s*[,;&]\\s*(?:[${letters}]\\s*)?\\d+)*\\s*\\]`, "gi");
}

/** "[ S1 , 4 ]" → ["S1", "S4"]: a bare number reuses the letter before it. */
function idsInGroup(group: string, letters: string): string[] {
  const ids: string[] = [];
  let letter = "";
  for (const m of group.matchAll(new RegExp(`([${letters}])?\\s*(\\d+)`, "gi"))) {
    if (m[1]) letter = m[1].toUpperCase();
    const id = `${letter}${Number(m[2])}`;
    if (letter && !ids.includes(id)) ids.push(id);
  }
  return ids;
}

/**
 * Splits text into text and marker parts. Whitespace right before a marker group is dropped so the chip sits
 * against the word it cites ("15 days [S1]." reads as "15 days S1." rather than leaving a gap before the period).
 */
export function splitMarkers(text: string, letters = "S"): MarkerPart[] {
  const parts: MarkerPart[] = [];
  let last = 0;
  for (const m of text.matchAll(groupPattern(letters))) {
    const start = m.index ?? 0;
    const before = text.slice(last, start).replace(/\s+$/, "");
    if (before) parts.push({ kind: "text", text: before });
    parts.push({ kind: "markers", ids: idsInGroup(m[0], letters) });
    last = start + m[0].length;
  }
  if (last < text.length) parts.push({ kind: "text", text: text.slice(last) });
  return parts;
}

/** Every marker id that appears in the text, in order of first appearance. */
export function markerIds(text: string, letters = "S"): string[] {
  const seen: string[] = [];
  for (const part of splitMarkers(text, letters)) {
    if (part.kind === "markers") for (const id of part.ids) if (!seen.includes(id)) seen.push(id);
  }
  return seen;
}
