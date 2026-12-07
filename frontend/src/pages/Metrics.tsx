// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Metrics (auditor/admin): live usage and quality from the audit log, plus offline evaluation results (GET /metrics).
// Numbers that were not measured are shown as "—" or an explicit note, never estimated.
import { BarChart3 } from "lucide-react";
import { useMetrics } from "../api/metrics";
import type { Metrics } from "../api/types";
import { KpiTile, KpiTileSkeleton } from "../components/metrics/KpiTile";
import { ModeSplit } from "../components/metrics/ModeSplit";
import { OfflineEvalTable } from "../components/metrics/OfflineEvalTable";
import { OutcomeChart } from "../components/metrics/OutcomeChart";
import { DASH, duration, pct, seconds, share } from "../components/metrics/format";
import { Card, CardHeader, EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";

export default function MetricsPage() {
  const metrics = useMetrics();

  return (
    <>
      <PageHeader
        title="Metrics"
        description="Usage and answer quality from the audit log, and results of the offline evaluation."
      />

      {metrics.isPending ? (
        <MetricsSkeleton />
      ) : metrics.isError ? (
        <ErrorState title="Couldn't load metrics" error={metrics.error} onRetry={() => metrics.refetch()} />
      ) : (
        <MetricsView m={metrics.data} />
      )}
    </>
  );
}

function MetricsView({ m }: { m: Metrics }) {
  const { usage, feedback, latency, time_to_answer: tta } = m;
  const answeredTotal = usage.answered + usage.with_conflict;
  const ratings = feedback.up + feedback.down;
  const manual = tta.manual_baseline_median_s;
  const saved = manual != null && manual > 0 ? 1 - tta.assisted_median_s / manual : null;

  return (
    <div className="space-y-6">
      <section aria-label="Key figures" className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        <KpiTile
          label="Questions"
          value={usage.questions}
          sub={`${usage.compare} document comparison${usage.compare === 1 ? "" : "s"}`}
        />
        <KpiTile
          label="Answered"
          value={share(answeredTotal, usage.questions)}
          sub={`${answeredTotal} answered, ${usage.with_conflict} of them with a policy conflict`}
        />
        <KpiTile label="Abstained" value={share(usage.abstained, usage.questions)} sub={`${usage.abstained} refused, no reliable evidence`} />
        <KpiTile
          label="Helpful rate"
          value={ratings > 0 ? pct(feedback.helpful_rate) : DASH}
          sub={ratings > 0 ? `${feedback.up} helpful · ${feedback.down} not helpful` : "No ratings yet"}
        />
        <KpiTile label="Median latency" value={duration(latency.median_ms)} sub={`p95 ${duration(latency.p95_ms)}`} />
        <KpiTile
          label="Time to answer"
          value={seconds(tta.assisted_median_s)}
          sub={
            manual == null ? (
              "Manual baseline not measured yet"
            ) : (
              <>
                vs {seconds(manual)} searching manually
                {saved !== null && (
                  <>
                    {" · "}
                    <span className="font-medium text-ink">{pct(saved)} {saved >= 0 ? "saved" : "slower"}</span>
                  </>
                )}
              </>
            )
          }
        />
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Card>
          <CardHeader title="Answer outcomes" description="How each question ended. Abstaining is correct when the documents don't answer." />
          <div className="px-5 py-4">
            {usage.questions === 0 ? (
              <EmptyState icon={BarChart3} title="No questions yet" description="Outcomes appear once people use the Ask page." />
            ) : (
              <OutcomeChart usage={usage} />
            )}
          </div>
        </Card>
        <Card>
          <CardHeader title="Answer mode" description="Answers produced by the language model vs the extractive fallback." />
          <div className="px-5 py-4">
            <ModeSplit modes={m.modes} compare={usage.compare} />
          </div>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <CardHeader
          title="Offline evaluation"
          description="Measured by the eval scripts against hand-labelled questions with known answers."
        />
        <OfflineEvalTable evalResults={m.offline_eval} />
      </Card>
    </div>
  );
}

function MetricsSkeleton() {
  return (
    <div className="space-y-6" role="status" aria-label="Loading metrics">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }).map((_, i) => (
          <KpiTileSkeleton key={i} />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Card className="space-y-3 p-5">
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-56 w-full" />
        </Card>
        <Card className="space-y-3 p-5">
          <Skeleton className="h-5 w-32" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-full" />
        </Card>
      </div>
      <Card className="space-y-3 p-5">
        <Skeleton className="h-5 w-40" />
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-4 w-full" />
        ))}
      </Card>
    </div>
  );
}
