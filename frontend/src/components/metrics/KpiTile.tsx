// Owner: Monika (M9) — one headline number with a label and a short context line.
import type { ReactNode } from "react";
import { Card, Skeleton } from "../ui";

export function KpiTile({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <Card className="min-w-0 px-4 py-4">
      <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">{label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums tracking-tight text-ink">{value}</p>
      {sub && <p className="mt-1 text-xs leading-4 text-ink-muted">{sub}</p>}
    </Card>
  );
}

export function KpiTileSkeleton() {
  return (
    <Card className="space-y-2 px-4 py-4">
      <Skeleton className="h-3 w-20" />
      <Skeleton className="h-7 w-16" />
      <Skeleton className="h-3 w-24" />
    </Card>
  );
}
