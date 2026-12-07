// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
/** "2025-04-01" -> "Apr 1, 2025"; null -> em dash. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "\u2014";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
