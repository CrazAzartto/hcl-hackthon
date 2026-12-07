// Placeholder (S0). Replaced by the page owner.
import { History } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function VersionsPage() {
  return (
    <>
      <PageHeader title="Version history" description="Every version of each policy family and which one is current." />
      <EmptyState icon={History} title="Coming soon" description="This screen is being built." />
    </>
  );
}
