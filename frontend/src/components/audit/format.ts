// Owner: Monika (M8) — date/number helpers for the audit views.
/** "Dec 7, 2026, 11:20 AM"; compact = no year (for table rows). */
export function formatDateTime(iso: string | null | undefined, compact = false): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        year: compact ? undefined : "numeric",
        hour: "numeric",
        minute: "2-digit",
      });
}

export function formatPercent(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`;
}
