import type { ReactNode } from 'react';

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-2.5 rounded-2xl border border-dashed border-line-strong bg-paper/60 px-4 py-10 text-center">
      {icon ? (
        <div
          aria-hidden="true"
          className="flex size-11 items-center justify-center rounded-full bg-surface text-ink-muted shadow-xs"
        >
          {icon}
        </div>
      ) : (
        <svg
          aria-hidden="true"
          viewBox="0 0 48 48"
          fill="none"
          className="size-11 text-ink-muted/60"
        >
          <rect x="8" y="10" width="32" height="28" rx="6" stroke="currentColor" strokeWidth="2" />
          <path d="M16 20H32M16 27H25" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      )}
      <h2 className="text-base font-semibold text-ink sm:text-lg">{title}</h2>
      {description && <p className="max-w-md text-sm text-ink-muted">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
