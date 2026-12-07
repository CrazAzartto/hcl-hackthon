// Renders answer text, turning every "[S1]" marker into an inline CitationChip.
import { Fragment } from "react";
import { CitationChip } from "./CitationChip";
import type { SourceRef } from "./source";

const MARKER = /\[(S\d+)\]/g;

export function AnswerText({
  text,
  sources,
  onOpenSource,
  className,
}: {
  text: string;
  sources: Map<string, SourceRef>;
  onOpenSource: (s: SourceRef) => void;
  className?: string;
}) {
  // split() with a capture group keeps the markers at odd indexes: ["text ", "S1", ". more ", "S2", ""]
  const parts = text.split(MARKER);
  return (
    <p className={className}>
      {parts.map((part, i) =>
        i % 2 === 1 ? (
          <CitationChip key={i} marker={part} source={sources.get(part)} onOpen={onOpenSource} />
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </p>
  );
}
