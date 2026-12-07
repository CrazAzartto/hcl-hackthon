// Renders answer text, turning every source marker into an inline CitationChip.
// Parsing is tolerant: "[S1]", "[ S1 ]", "[S1, S4]" and "[S1][S3]" all become chips (see lib/markers).
import { Fragment } from "react";
import { splitMarkers } from "../../lib/markers";
import { CitationChip } from "./CitationChip";
import type { SourceRef } from "./source";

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
  return (
    <p className={className}>
      {splitMarkers(text).map((part, i) =>
        part.kind === "markers" ? (
          <span key={i} className="ml-1 whitespace-nowrap">
            {part.ids.map((id, j) => (
              <Fragment key={id}>
                {j > 0 && " "}
                <CitationChip marker={id} source={sources.get(id)} onOpen={onOpenSource} />
              </Fragment>
            ))}
          </span>
        ) : (
          <Fragment key={i}>{part.text}</Fragment>
        ),
      )}
    </p>
  );
}
