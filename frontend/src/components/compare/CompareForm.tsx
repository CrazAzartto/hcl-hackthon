// Owner: Monika (M7) — choose document A (older / from) and B (newer / to), an optional topic, then compare.
import { ArrowLeftRight, GitCompare, History } from "lucide-react";
import type { FormEvent } from "react";
import type { Family } from "../../api/types";
import { Button, Card, Input } from "../ui";
import { DocPicker, docLabel, flattenFamilies, type DocOption } from "./DocPicker";

export interface CompareSelection {
  a: number | null;
  b: number | null;
  topic: string;
}

/** The version of the same family with the latest effective date before `doc`'s. */
export function previousVersion(doc: DocOption | undefined, all: DocOption[]): DocOption | undefined {
  if (!doc?.effective_date) return undefined;
  return all
    .filter((d) => d.family === doc.family && d.id !== doc.id && d.effective_date !== null && d.effective_date < doc.effective_date!)
    .sort((x, y) => (y.effective_date ?? "").localeCompare(x.effective_date ?? ""))[0];
}

export function CompareForm({
  families,
  value,
  onChange,
  onSubmit,
  loading,
  showErrors,
}: {
  families: Family[];
  value: CompareSelection;
  onChange: (next: CompareSelection) => void;
  onSubmit: (sel: CompareSelection) => void;
  loading: boolean;
  showErrors: boolean;
}) {
  const all = flattenFamilies(families);
  const docA = all.find((d) => d.id === value.a);
  const prev = previousVersion(docA, all);

  const errorA = showErrors && value.a === null ? "Choose document A." : undefined;
  const errorB =
    showErrors && value.b === null
      ? "Choose document B."
      : showErrors && value.a !== null && value.a === value.b
        ? "Choose a different document from A."
        : undefined;

  function submit(e: FormEvent) {
    e.preventDefault();
    onSubmit(value);
  }

  return (
    <Card>
      <form onSubmit={submit} noValidate className="space-y-4 px-5 py-4">
        <div className="grid items-start gap-3 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
          <DocPicker
            label="Document A"
            hint="from (usually older)"
            families={families}
            value={value.a}
            onChange={(a) => onChange({ ...value, a })}
            error={errorA}
          />
          <button
            type="button"
            onClick={() => onChange({ ...value, a: value.b, b: value.a })}
            aria-label="Swap documents A and B"
            title="Swap A and B"
            className="mx-auto mt-0 inline-flex h-9 w-9 items-center justify-center rounded border border-border bg-surface text-ink-muted transition-colors hover:bg-slate-50 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary md:mt-7"
          >
            <ArrowLeftRight className="h-4 w-4" aria-hidden />
          </button>
          <DocPicker
            label="Document B"
            hint="to (usually newer)"
            families={families}
            value={value.b}
            onChange={(b) => onChange({ ...value, b })}
            error={errorB}
          />
        </div>

        <div className="grid items-end gap-3 md:grid-cols-[minmax(0,1fr)_auto]">
          <Input
            label="Topic (optional)"
            placeholder="e.g. claim submission deadline"
            maxLength={300}
            value={value.topic}
            onChange={(e) => onChange({ ...value, topic: e.target.value })}
            hint="Leave empty to compare every matched section."
          />
          <div className="flex flex-wrap items-center gap-2 md:mb-[22px]">
            {prev && docA && (
              <Button
                variant="secondary"
                disabled={loading}
                onClick={() => onSubmit({ ...value, a: prev.id, b: docA.id })}
                title={`Compare ${docLabel(docA)} with ${docLabel(prev)}`}
              >
                <History className="h-4 w-4" aria-hidden />
                Compare with previous version ({prev.version ? `v${prev.version}` : "older"})
              </Button>
            )}
            <Button type="submit" loading={loading}>
              {!loading && <GitCompare className="h-4 w-4" aria-hidden />}
              {loading ? "Comparing" : "Compare"}
            </Button>
          </div>
        </div>
      </form>
    </Card>
  );
}
