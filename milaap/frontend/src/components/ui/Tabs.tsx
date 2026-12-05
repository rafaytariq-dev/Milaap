import type { ReactNode } from 'react';
import { cx } from './cx';

export interface TabOption<T extends string> {
  value: T;
  label: string;
  icon?: ReactNode;
  badge?: number;
}

export function Tabs<T extends string>({
  label,
  value,
  options,
  onChange,
  className,
}: {
  label: string;
  value: T;
  options: readonly TabOption<T>[];
  onChange: (next: T) => void;
  className?: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className={cx(
        'inline-flex flex-wrap gap-1 rounded-xl border border-line bg-stone/60 p-1',
        className,
      )}
    >
      {options.map((opt) => {
        const selected = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            role="tab"
            aria-selected={selected}
            onClick={() => {
              onChange(opt.value);
            }}
            className={cx(
              'inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-[8px] px-3.5 py-2 text-sm font-medium transition-colors duration-150',
              selected
                ? 'bg-surface text-accent-700 shadow-xs'
                : 'text-ink-muted hover:text-ink',
            )}
          >
            {opt.icon && (
              <span aria-hidden="true" className="inline-flex shrink-0 items-center">
                {opt.icon}
              </span>
            )}
            <span>{opt.label}</span>
            {opt.badge !== undefined && opt.badge > 0 && (
              <span className="rounded-full bg-accent-50 px-1.5 py-0.5 text-xs font-semibold text-accent-700 tabular-nums">
                {opt.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
