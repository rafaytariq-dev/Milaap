import type { ComponentProps } from 'react';
import {
  controlClass,
  FieldError,
  FieldHint,
  FieldLabel,
  useFieldIds,
  type FieldChrome,
} from './Field';
import { cx } from './cx';

export type TextAreaProps = FieldChrome & Omit<ComponentProps<'textarea'>, 'children'>;

export function TextArea({
  label,
  hint,
  error,
  requiredMark,
  id,
  className,
  rows = 3,
  ...props
}: TextAreaProps) {
  const ids = useFieldIds(id, hint, error);
  return (
    <div className={cx('flex flex-col gap-1.5', className)}>
      <FieldLabel htmlFor={ids.controlId} requiredMark={requiredMark}>
        {label}
      </FieldLabel>
      <FieldHint id={ids.hintId}>{hint}</FieldHint>
      <textarea
        id={ids.controlId}
        rows={rows}
        aria-invalid={error ? true : undefined}
        aria-describedby={ids.describedBy}
        className={controlClass(Boolean(error))}
        {...props}
      />
      <FieldError id={ids.errorId}>{error}</FieldError>
    </div>
  );
}
