// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
import { AlertTriangle, RotateCw } from "lucide-react";
import { errorMessage } from "../../api/client";
import { Button } from "./Button";

export function ErrorState({
  title = "Something went wrong",
  error,
  onRetry,
}: {
  title?: string;
  error?: unknown;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded border border-rose-200 bg-rose-50/50 px-6 py-10 text-center"
    >
      <AlertTriangle className="mb-3 h-6 w-6 text-danger" aria-hidden />
      <h3 className="text-base font-semibold text-ink">{title}</h3>
      {error !== undefined && <p className="mt-1 max-w-md text-sm text-ink-muted">{errorMessage(error)}</p>}
      {onRetry && (
        <Button variant="secondary" size="sm" className="mt-4" onClick={onRetry}>
          <RotateCw className="h-3.5 w-3.5" aria-hidden /> Retry
        </Button>
      )}
    </div>
  );
}
