// Owner: Monika (M9) — number formatting for metrics. null/undefined always renders as an em dash.
export const DASH = "—";

export function pct(v: number | null | undefined, digits = 0): string {
  return v == null || Number.isNaN(v) ? DASH : `${(v * 100).toFixed(digits)}%`;
}

/** part / whole as a percentage, or a dash when whole is 0. */
export function share(part: number, whole: number): string {
  return whole > 0 ? pct(part / whole) : DASH;
}

export function duration(ms: number | null | undefined): string {
  if (ms == null) return DASH;
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`;
}

export function seconds(s: number | null | undefined): string {
  if (s == null) return DASH;
  return s < 120 ? `${Math.round(s * 10) / 10} s` : `${(s / 60).toFixed(1)} min`;
}
