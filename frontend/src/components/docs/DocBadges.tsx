// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Small badges used wherever a document is shown (library, upload result, detail, versions).
import { Globe, Lock, Users } from "lucide-react";
import type { DocStatus, Visibility } from "../../api/types";
import { Badge, type BadgeTone } from "../ui";

export function VersionBadge({ version }: { version: string | null }) {
  return version ? (
    <Badge tone="neutral" className="font-mono">v{version}</Badge>
  ) : (
    <Badge tone="outline-danger">No version</Badge>
  );
}

const statusTone: Record<DocStatus, BadgeTone> = {
  approved: "success",
  draft: "neutral",
  superseded: "warning",
  unknown: "outline-danger",
};

export function StatusBadge({ status }: { status: DocStatus }) {
  return <Badge tone={statusTone[status]} className="capitalize">{status}</Badge>;
}

const visibilityIcon = { public: Globe, internal: Users, restricted: Lock };
const visibilityTone: Record<Visibility, BadgeTone> = { public: "info", internal: "neutral", restricted: "danger" };

export function VisibilityBadge({ visibility }: { visibility: Visibility }) {
  const Icon = visibilityIcon[visibility];
  return (
    <Badge tone={visibilityTone[visibility]} className="capitalize">
      <Icon className="h-3 w-3" aria-hidden />
      {visibility}
    </Badge>
  );
}
