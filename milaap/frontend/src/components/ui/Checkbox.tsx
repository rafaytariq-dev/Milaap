import type { ComponentProps, ReactNode } from 'react';
import { FieldError, useFieldIds } from './Field';
import { cx } from './cx';

export type CheckboxProps = Omit<ComponentProps<'input'>, 'type' | 'children'> & {
  label: ReactNode;
  hint?: ReactNode;
  error?: string;
};

export function Checkbox({ label, hint, error, id, className, ...props }: CheckboxProps) {
  const ids = useFieldIds(id, hint, error);
  return (
    <div className={cx('flex flex-col gap-1', className)}>
      <div className="flex items-start gap-2">
        <input
          id={ids.controlId}
          type="checkbox"
          aria-invalid={error ? true : undefined}
          aria-describedby={ids.describedBy}
          className="mt-0.5 size-5 shrink-0 accent-accent-600 disabled:cursor-not-allowed"
          {...props}
        />
        <label htmlFor={ids.controlId} className="text-sm text-ink">
          {label}
        </label>
      </div>
      {ids.hintId && (
        <p id={ids.hintId} className="pl-7 text-sm text-ink-muted">
          {hint}
        </p>
      )}
      <FieldError id={ids.errorId}>{error}</FieldError>
    </div>
  );
}
