// Owner: Monika (M7) — one place for how each change type looks (badge tone + label).
import type { ChangeKind } from "../../api/types";
import type { BadgeTone } from "../ui";

export const CHANGE_ORDER: ChangeKind[] = ["modified", "added", "removed", "same"];

export const CHANGE_LABEL: Record<ChangeKind, string> = {
  same: "Unchanged",
  modified: "Modified",
  added: "Added",
  removed: "Removed",
};

export const CHANGE_TONE: Record<ChangeKind, BadgeTone> = {
  same: "neutral",
  modified: "warning",
  added: "success",
  removed: "danger",
};
