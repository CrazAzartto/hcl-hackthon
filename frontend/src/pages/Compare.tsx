// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Placeholder (S0). Replaced by the page owner.
import { GitCompare } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function ComparePage() {
  return (
    <>
      <PageHeader title="Compare documents" description="See clause-level changes between two policy versions." />
      <EmptyState icon={GitCompare} title="Coming soon" description="This screen is being built." />
    </>
  );
}
