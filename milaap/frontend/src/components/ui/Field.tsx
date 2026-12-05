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
    'min-h-11 w-full rounded-[10px] border bg-surface px-3.5 py-2.5 text-base text-ink placeholder:text-ink-muted/75 transition-colors duration-150 focus:border-accent-700 focus:outline-none focus:ring-2 focus:ring-accent-700/20 disabled:cursor-not-allowed disabled:bg-stone disabled:text-ink-muted',
    invalid ? 'border-danger focus:border-danger focus:ring-danger/20' : 'border-line-strong',
    extra,
  );
