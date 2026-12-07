// Placeholder (S0). Replaced by the page owner.
import { Upload } from "lucide-react";
import { EmptyState, PageHeader } from "../components/ui";

export default function UploadPage() {
  return (
    <>
      <PageHeader title="Upload document" description="Add a PDF, DOCX or TXT policy to the library." />
      <EmptyState icon={Upload} title="Coming soon" description="This screen is being built." />
    </>
  );
}
