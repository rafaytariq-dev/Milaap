import type { ReactNode } from 'react';
import { cx } from './cx';

export function Kbd({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <kbd
      className={cx(
        'inline-flex min-w-5 items-center justify-center rounded border border-line-strong bg-paper px-1.5 py-0.5 font-sans text-[11px] font-semibold text-ink-muted shadow-2xs',
        className,
      )}
    >
      {children}
    </kbd>
  );
}
