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

export interface SelectOption {
  value: string;
  label: string;
}

export type SelectFieldProps = FieldChrome &
  Omit<ComponentProps<'select'>, 'children'> & {
    options: SelectOption[];
    /** First, empty option, e.g. "Choose a camp" or "All camps". */
    placeholder?: string;
  };

export function SelectField({
  label,
  hint,
  error,
  requiredMark,
  id,
  className,
  options,
  placeholder,
  ...props
}: SelectFieldProps) {
  const ids = useFieldIds(id, hint, error);
  return (
    <div className={cx('flex flex-col gap-1.5', className)}>
      <FieldLabel htmlFor={ids.controlId} requiredMark={requiredMark}>
        {label}
      </FieldLabel>
      <FieldHint id={ids.hintId}>{hint}</FieldHint>
      <select
        id={ids.controlId}
        aria-invalid={error ? true : undefined}
        aria-describedby={ids.describedBy}
        className={controlClass(Boolean(error), 'min-h-10')}
        {...props}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <FieldError id={ids.errorId}>{error}</FieldError>
    </div>
  );
}
