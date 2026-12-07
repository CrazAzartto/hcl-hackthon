// Placeholder (S0). Replaced by the page owner.
import { FileText } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function DocumentDetailPage() {
  return (
    <>
      <PageHeader title="Document" description="Sections, passages and version information." />
      <EmptyState icon={FileText} title="Coming soon" description="This screen is being built." />
    </>
  );
}
