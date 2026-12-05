import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { cx } from './cx';

export type KpiTone = 'neutral' | 'accent' | 'warn' | 'ok' | 'danger' | 'agent';

const accentBorder: Record<KpiTone, string> = {
  neutral: 'border-line',
  accent: 'border-accent-100 bg-accent-50/40',
  warn: 'border-warn/30 bg-warn-soft/60',
  ok: 'border-ok/25 bg-ok-soft/60',
  danger: 'border-danger/30 bg-danger-soft/60',
  agent: 'border-agent/25 bg-agent-soft/60',
};

export function KpiTile({
  label,
  value,
  hint,
  icon,
  to,
  tone = 'neutral',
  className,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  icon?: ReactNode;
  to?: string;
  tone?: KpiTone;
  className?: string;
}) {
  const inner = (
    <div
      className={cx(
        'flex h-full flex-col justify-between gap-2 rounded-2xl border bg-surface p-4 shadow-xs transition-colors duration-150',
        accentBorder[tone],
        to && 'hover:border-accent-600/50',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold tracking-wide text-ink-muted uppercase">{label}</span>
        {icon && (
          <span aria-hidden="true" className="text-ink-muted">
            {icon}
          </span>
        )}
      </div>
      <div className="text-3xl font-semibold tracking-tight text-ink tabular-nums">{value}</div>
      {hint && <p className="text-xs text-ink-muted">{hint}</p>}
    </div>
  );

  if (to) {
    return (
      <Link to={to} className="block h-full rounded-2xl">
        {inner}
      </Link>
    );
  }
  return inner;
}
