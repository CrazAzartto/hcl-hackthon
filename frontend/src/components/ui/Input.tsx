// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
import clsx from "clsx";
import { forwardRef, useId, type InputHTMLAttributes } from "react";
import { fieldClass } from "./fieldStyles";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, hint, error, id, className, ...rest },
  ref,
) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const helpId = `${inputId}-help`;
  return (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-sm font-medium text-ink">
          {label}
        </label>
      )}
      <input
        ref={ref}
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? helpId : undefined}
        className={clsx(fieldClass, error ? "border-danger" : "border-border", className)}
        {...rest}
      />
      {(error || hint) && (
        <p id={helpId} className={clsx("text-xs", error ? "text-danger" : "text-ink-muted")}>
          {error ?? hint}
        </p>
      )}
    </div>
  );
});
