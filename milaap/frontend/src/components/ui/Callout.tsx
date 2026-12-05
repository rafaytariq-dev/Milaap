import type { ReactNode } from 'react';
import { Info, Lock, ShieldAlert } from 'lucide-react';
import { cx } from './cx';

export type CalloutTone = 'info' | 'warn' | 'privacy' | 'danger' | 'ok';

const styles: Record<CalloutTone, string> = {
  info: 'border-info/25 bg-info-soft text-ink',
  warn: 'border-warn/30 bg-warn-soft text-warn',
  privacy: 'border-accent-100 bg-accent-50/75 text-ink',
  danger: 'border-danger/30 bg-danger-soft text-danger',
  ok: 'border-ok/25 bg-ok-soft text-ok',
};

const icons: Record<CalloutTone, typeof Info> = {
  info: Info,
  warn: ShieldAlert,
  privacy: Lock,
  danger: ShieldAlert,
  ok: Info,
};

export function Callout({
  tone = 'info',
  title,
  children,
  className,
  role,
}: {
  tone?: CalloutTone;
  title?: ReactNode;
  children: ReactNode;
  className?: string;
  role?: 'status' | 'alert';
}) {
  const Icon = icons[tone];
  return (
    <div
      role={role}
      className={cx('flex items-start gap-3 rounded-[10px] border p-3.5 text-sm', styles[tone], className)}
    >
      <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0 space-y-0.5">
        {title && <p className="font-semibold">{title}</p>}
        <div className="leading-relaxed">{children}</div>
      </div>
    </div>
  );
}
