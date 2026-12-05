import type { ComponentProps, ReactNode } from 'react';
import {
  controlClass,
  FieldError,
  FieldHint,
  FieldLabel,
  useFieldIds,
  type FieldChrome,
} from './Field';
import { cx } from './cx';

export type TextFieldProps = FieldChrome &
  Omit<ComponentProps<'input'>, 'children'> & {
    /** Optional decorative icon placed inside the left edge of the input. */
    leading?: ReactNode;
    /** Rendered after the input inside the same row, e.g. a show/hide toggle. */
    trailing?: ReactNode;
  };

export function TextField({
  label,
  hint,
  error,
  requiredMark,
  id,
  className,
  leading,
  trailing,
  ...props
}: TextFieldProps) {
  const ids = useFieldIds(id, hint, error);
  return (
    <div className={cx('flex flex-col gap-1.5', className)}>
      <FieldLabel htmlFor={ids.controlId} requiredMark={requiredMark}>
        {label}
      </FieldLabel>
      <FieldHint id={ids.hintId}>{hint}</FieldHint>
      <div className="flex items-stretch gap-2">
        <div className="relative flex-1">
          {leading && (
            <span
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-ink-muted"
            >
              {leading}
            </span>
          )}
          <input
            id={ids.controlId}
            aria-invalid={error ? true : undefined}
            aria-describedby={ids.describedBy}
            className={controlClass(Boolean(error), leading ? 'pl-10' : undefined)}
            {...props}
          />
        </div>
        {trailing}
      </div>
      <FieldError id={ids.errorId}>{error}</FieldError>
    </div>
  );
}
