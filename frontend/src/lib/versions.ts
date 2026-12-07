// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Version helpers shared by the Versions and Library pages: which version is current, and which two
// versions a "Compare versions" link should open on /compare?a=<older>&b=<newer>.
import type { FamilyVersion } from "../api/types";

const today = new Date().toISOString().slice(0, 10); // YYYY-MM-DD, compares correctly as a string

export function isFuture(v: FamilyVersion) {
  return v.effective_date != null && v.effective_date > today;
}

/** The version answers use: the approved one with the latest effective date that is not in the future. */
export function currentVersionId(versions: FamilyVersion[]): number | null {
  const live = versions
    .filter((v) => v.status === "approved" && !isFuture(v))
    .sort((a, b) => (b.effective_date ?? "").localeCompare(a.effective_date ?? ""));
  return live[0]?.id ?? null;
}

/** Oldest first; versions without a date go last. */
export function byEffectiveDate(versions: FamilyVersion[]) {
  return [...versions].sort((a, b) => (a.effective_date ?? "9999").localeCompare(b.effective_date ?? "9999"));
}

/**
 * Most useful pair to compare, or null when the family has fewer than 2 versions:
 * the current version vs the next one if a newer version is coming (Leave v3.0 → v4.0),
 * otherwise the previous version vs the current one (Travel v1.0 → v2.0).
 */
export function comparePair(versions: FamilyVersion[]): { a: number; b: number } | null {
  if (versions.length < 2) return null;
  const ordered = byEffectiveDate(versions);
  const currentId = currentVersionId(versions);
  const i = currentId == null ? ordered.length - 1 : ordered.findIndex((v) => v.id === currentId);
  if (i < ordered.length - 1) return { a: ordered[i].id, b: ordered[i + 1].id };
  return { a: ordered[i - 1].id, b: ordered[i].id };
}

export function compareUrl(versions: FamilyVersion[]): string | null {
  const pair = comparePair(versions);
  return pair ? `/compare?a=${pair.a}&b=${pair.b}` : null;
}
