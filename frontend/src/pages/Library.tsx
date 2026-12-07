// Placeholder (S0). Replaced by the page owner.
import { Library } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function LibraryPage() {
  return (
    <>
      <PageHeader title="Document library" description="All policy documents you have access to." />
      <EmptyState icon={Library} title="Coming soon" description="This screen is being built." />
    </>
  );
}
