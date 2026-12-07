// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Placeholder (S0). Replaced by the page owner.
import { BarChart3 } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function MetricsPage() {
  return (
    <>
      <PageHeader title="Metrics" description="Usage, answer quality and evaluation results." />
      <EmptyState icon={BarChart3} title="Coming soon" description="This screen is being built." />
    </>
  );
}
