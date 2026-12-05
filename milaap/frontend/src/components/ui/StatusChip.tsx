import type { ReactNode } from 'react';
import { cx } from './cx';
import { getStatusMeta } from './status';

export type StatusTone = 'neutral' | 'info' | 'ok' | 'warn' | 'danger' | 'agent' | 'human';

const toneClass: Record<StatusTone, string> = {
  neutral: 'bg-stone/70 text-ink border-line',
  info: 'bg-info-soft text-info border-info/25',
  ok: 'bg-ok-soft text-ok border-ok/25',
  warn: 'bg-warn-soft text-warn border-warn/30',
  danger: 'bg-danger-soft text-danger border-danger/30',
  agent: 'bg-agent-soft text-agent border-agent/25',
  human: 'bg-human-soft text-human border-human/25',
};

export function StatusChip({
  tone,
  status,
  description,
  icon,
  children,
  className,
}: {
  tone?: StatusTone;
  status?: string;
  description?: string;
  icon?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  const meta = status ? getStatusMeta(status) : null;
  const resolvedTone = tone ?? meta?.tone ?? 'neutral';
  const label = children ?? meta?.label ?? status;
  const tooltip = description ?? meta?.description;

  return (
    <span
      title={tooltip}
      className={cx(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap',
        toneClass[resolvedTone],
        className,
      )}
    >
      {icon ? (
        <span aria-hidden="true" className="inline-flex shrink-0 items-center">
          {icon}
        </span>
      ) : (
        <span aria-hidden="true" className="inline-block size-1.5 rounded-full bg-current" />
      )}
      {label}
    </span>
  );
}
