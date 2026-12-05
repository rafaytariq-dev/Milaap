import type { ReactNode } from 'react';
import { cx } from './cx';

export type BadgeTone = 'neutral' | 'accent' | 'agent' | 'human' | 'warn' | 'ok' | 'danger';

const tones: Record<BadgeTone, string> = {
  neutral: 'border-line bg-stone/70 text-ink-muted',
  accent: 'border-accent-100 bg-accent-50 text-accent-700',
  agent: 'border-agent/25 bg-agent-soft text-agent',
  human: 'border-human/25 bg-human-soft text-human',
  warn: 'border-warn/30 bg-warn-soft text-warn',
  ok: 'border-ok/25 bg-ok-soft text-ok',
  danger: 'border-danger/30 bg-danger-soft text-danger',
};

export function Badge({
  tone = 'neutral',
  icon,
  children,
  className,
}: {
  tone?: BadgeTone;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        tones[tone],
        className,
      )}
    >
      {icon && (
        <span aria-hidden="true" className="inline-flex shrink-0 items-center">
          {icon}
        </span>
      )}
      {children}
    </span>
  );
}
