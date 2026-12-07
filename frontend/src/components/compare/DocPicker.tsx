// Owner: Monika (M7) — native <select> of every visible document, grouped by policy family (GET /families).
import clsx from "clsx";
import { useId } from "react";
import type { Family, FamilyVersion } from "../../api/types";
import { formatDate } from "../../lib/format";
import { StatusBadge } from "../docs/DocBadges";
import { fieldClass } from "../ui/fieldStyles";

export interface DocOption extends FamilyVersion {
  family: string;
}

/** Flattens /families into one list (newest first inside each family) for lookups. */
export function flattenFamilies(families: Family[]): DocOption[] {
  return families.flatMap((f) => sortVersions(f.versions).map((v) => ({ ...v, family: f.family })));
}

/** Newest effective date first; undated versions last. */
export function sortVersions<T extends { effective_date: string | null }>(versions: T[]): T[] {
  return [...versions].sort((a, b) => (b.effective_date ?? "").localeCompare(a.effective_date ?? ""));
}

export function docLabel(d: Pick<DocOption, "family" | "version">): string {
  return `${d.family} ${d.version ? `v${d.version}` : "(no version)"}`;
}

export function DocPicker({
  label,
  hint,
  families,
  value,
  onChange,
  error,
}: {
  label: string;
  hint: string;
  families: Family[];
  value: number | null;
  onChange: (id: number | null) => void;
  error?: string;
}) {
  const id = useId();
  const selected = flattenFamilies(families).find((d) => d.id === value);

  return (
    <div className="min-w-0 space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium text-ink">
        {label} <span className="font-normal text-ink-muted">· {hint}</span>
      </label>
      <select
        id={id}
        value={value ?? ""}
        aria-invalid={error ? true : undefined}
        aria-describedby={`${id}-meta`}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
        className={clsx(fieldClass, "pr-8", error ? "border-danger" : "border-border")}
      >
        <option value="">Select a document</option>
        {families.map((f) => (
          <optgroup key={f.family} label={f.family}>
            {sortVersions(f.versions).map((v) => (
              <option key={v.id} value={v.id}>
                {docLabel({ family: f.family, version: v.version })} · {v.status}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <div id={`${id}-meta`} className="flex min-h-[22px] flex-wrap items-center gap-2 text-xs text-ink-muted">
        {error ? (
          <span className="text-danger">{error}</span>
        ) : selected ? (
          <>
            <StatusBadge status={selected.status} />
            <span>Effective {formatDate(selected.effective_date)}</span>
          </>
        ) : null}
      </div>
    </div>
  );
}
