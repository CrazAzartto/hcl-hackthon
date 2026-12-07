// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// /versions — every policy family with a timeline of its versions (GET /families).
// ?family=<name> narrows the page to one family (the "All versions" link on a document uses it).
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { History } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { listFamilies, queryKeys } from "../api/documents";
import type { Family, FamilyVersion } from "../api/types";
import { StatusBadge } from "../components/docs/DocBadges";
import { Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Select, SkeletonText } from "../components/ui";
import { formatDate } from "../lib/format";

const today = new Date().toISOString().slice(0, 10); // YYYY-MM-DD, compares correctly as a string

function isFuture(v: FamilyVersion) {
  return v.effective_date != null && v.effective_date > today;
}

/** The version answers use: the approved one with the latest effective date that is not in the future. */
function currentVersionId(versions: FamilyVersion[]): number | null {
  const live = versions
    .filter((v) => v.status === "approved" && !isFuture(v))
    .sort((a, b) => (b.effective_date ?? "").localeCompare(a.effective_date ?? ""));
  return live[0]?.id ?? null;
}

export default function VersionsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const selected = searchParams.get("family") ?? "";
  const families = useQuery({ queryKey: queryKeys.families, queryFn: listFamilies });

  const all = families.data ?? [];
  const shown = selected ? all.filter((f) => f.family === selected) : all;

  function selectFamily(value: string) {
    setSearchParams(value ? { family: value } : {}, { replace: true });
  }

  return (
    <>
      <PageHeader
        title="Version history"
        description="Every version of each policy family. Answers always use the current approved version."
        actions={
          <div className="w-64">
            <Select
              aria-label="Filter by family"
              placeholder="All families"
              options={all.map((f) => ({ value: f.family, label: f.family }))}
              value={selected}
              onChange={(e) => selectFamily(e.target.value)}
            />
          </div>
        }
      />

      {families.isPending ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[0, 1, 2, 3].map((i) => (
            <Card key={i} className="p-5">
              <SkeletonText lines={4} />
            </Card>
          ))}
        </div>
      ) : families.isError ? (
        <ErrorState title="Couldn't load version history" error={families.error} onRetry={() => families.refetch()} />
      ) : shown.length === 0 ? (
        <EmptyState
          icon={History}
          title={selected ? "Family not found" : "No policy families yet"}
          description={selected ? `No documents you can see belong to "${selected}".` : "Uploaded documents will be grouped here by family."}
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {shown.map((f) => (
            <FamilyCard key={f.family} family={f} />
          ))}
        </div>
      )}
    </>
  );
}

function FamilyCard({ family }: { family: Family }) {
  const currentId = currentVersionId(family.versions);
  // Oldest first, so the timeline reads top-to-bottom in time order.
  const versions = [...family.versions].sort((a, b) => (a.effective_date ?? "9999").localeCompare(b.effective_date ?? "9999"));

  return (
    <Card>
      <CardHeader
        title={family.family}
        description={`${versions.length} version${versions.length === 1 ? "" : "s"}`}
      />
      <CardBody>
        <ol className="relative space-y-4 border-l border-border pl-5">
          {versions.map((v) => {
            const current = v.id === currentId;
            const muted = v.status === "superseded";
            return (
              <li key={v.id} className="relative">
                <span
                  aria-hidden
                  className={clsx(
                    "absolute -left-[26px] top-2.5 h-2.5 w-2.5 rounded-full ring-4 ring-surface",
                    current ? "bg-primary" : muted ? "bg-slate-300" : "bg-slate-400",
                  )}
                />
                <Link
                  to={`/documents/${v.id}`}
                  className={clsx(
                    "block rounded border px-3 py-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                    current ? "border-primary/40 bg-primary-soft/50 hover:bg-primary-soft" : "border-transparent hover:bg-slate-50",
                    muted && "opacity-70",
                  )}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-medium text-ink">{v.version ? `v${v.version}` : "No version"}</span>
                    <StatusBadge status={v.status} />
                    {current && <Badge tone="primary">Current</Badge>}
                    {v.status === "approved" && isFuture(v) && <Badge tone="info">Not yet effective</Badge>}
                  </div>
                  <p className="mt-0.5 text-xs text-ink-muted">Effective {formatDate(v.effective_date)}</p>
                </Link>
              </li>
            );
          })}
        </ol>
      </CardBody>
    </Card>
  );
}
