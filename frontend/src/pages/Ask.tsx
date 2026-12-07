// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Placeholder (S0). Replaced by the page owner.
import { MessageSquareText } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function AskPage() {
  return (
    <>
      <PageHeader title="Ask a policy question" description="Get answers grounded in approved policy documents, with citations." />
      <EmptyState icon={MessageSquareText} title="Coming soon" description="This screen is being built." />
    </>
  );
}
