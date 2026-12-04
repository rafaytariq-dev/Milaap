import type { ReactNode } from 'react';
import { cx } from './cx';

export type StatusTone = 'neutral' | 'info' | 'ok' | 'warn' | 'danger';

const toneClass: Record<StatusTone, string> = {
  neutral: 'bg-paper text-ink border-line',
  info: 'bg-accent-50 text-accent-700 border-accent-100',
  ok: 'bg-ok/10 text-ok border-ok/30',
  warn: 'bg-warn/10 text-warn border-warn/30',
  danger: 'bg-danger/10 text-danger border-danger/30',
};

export function StatusChip({
  tone = 'neutral',
  children,
}: {
  tone?: StatusTone;
  children: ReactNode;
}) {
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap',
        toneClass[tone],
      )}
    >
      <span aria-hidden="true" className="inline-block size-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}
