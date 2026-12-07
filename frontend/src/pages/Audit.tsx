// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Placeholder (S0). Replaced by the page owner.
import { ClipboardList } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function AuditPage() {
  return (
    <>
      <PageHeader title="Audit log" description="Review past questions, answers, citations and feedback." />
      <EmptyState icon={ClipboardList} title="Coming soon" description="This screen is being built." />
    </>
  );
}
