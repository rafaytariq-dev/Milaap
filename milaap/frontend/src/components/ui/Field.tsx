import { useId, type ReactNode } from 'react';
import { cx } from './cx';

export interface FieldChrome {
  label: ReactNode;
  hint?: ReactNode;
  error?: string;
  /** Adds a visible "required" marker; pass `required` to the control as well. */
  requiredMark?: boolean;
}

/** Ids and ARIA wiring shared by every labelled control. */
export function useFieldIds(id: string | undefined, hint: unknown, error: unknown) {
  const generated = useId();
  const controlId = id ?? generated;
  const hintId = hint ? `${controlId}-hint` : undefined;
  const errorId = error ? `${controlId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined;
  return { controlId, hintId, errorId, describedBy };
}

export function FieldLabel({
  htmlFor,
  children,
  requiredMark,
}: {
  htmlFor: string;
  children: ReactNode;
  requiredMark?: boolean;
}) {
  return (
    <label htmlFor={htmlFor} className="text-sm font-medium text-ink">
      {children}
      {requiredMark && (
        <span className="text-danger" aria-hidden="true">
          {' '}
          *
        </span>
      )}
    </label>
  );
}

export function FieldHint({ id, children }: { id?: string; children: ReactNode }) {
  if (!id) return null;
  return (
    <p id={id} className="text-sm text-ink-muted">
      {children}
    </p>
  );
}

export function FieldError({ id, children }: { id?: string; children?: string }) {
  if (!id || !children) return null;
  return (
    <p id={id} className="text-sm font-medium text-danger">
      {children}
    </p>
  );
}

export const controlClass = (invalid: boolean, extra?: string) =>
  cx(
    'w-full rounded-md border bg-surface px-3 py-2 text-base text-ink placeholder:text-ink-muted/70 disabled:cursor-not-allowed disabled:bg-paper disabled:text-ink-muted',
    invalid ? 'border-danger' : 'border-line',
    extra,
  );
