import { Check, AlertTriangle } from 'lucide-react';
import { cx } from './cx';

export interface StepItem {
  key: string;
  label: string;
}

export function Stepper({
  steps,
  currentIndex,
  escalated = false,
  closed = false,
}: {
  steps: readonly StepItem[];
  currentIndex: number;
  escalated?: boolean;
  closed?: boolean;
}) {
  return (
    <nav aria-label="Case lifecycle" className="rounded-2xl border border-line bg-surface p-4 shadow-xs">
      <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
        {steps.map((step, idx) => {
          const done = !escalated && !closed && idx < currentIndex;
          const active = !escalated && !closed && idx === currentIndex;
          return (
            <li
              key={step.key}
              aria-current={active ? 'step' : undefined}
              className={cx(
                'flex items-center gap-2 rounded-[10px] border px-2.5 py-2 text-xs transition-colors',
                done
                  ? 'border-ok/25 bg-ok-soft text-ok'
                  : active
                    ? 'border-accent-600 bg-accent-50 font-semibold text-accent-700'
                    : 'border-line bg-paper/60 text-ink-muted',
              )}
            >
              <span
                aria-hidden="true"
                className={cx(
                  'flex size-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold tabular-nums',
                  done
                    ? 'bg-ok text-white'
                    : active
                      ? 'bg-accent-600 text-white'
                      : 'bg-stone text-ink-muted',
                )}
              >
                {done ? <Check className="size-3" /> : idx + 1}
              </span>
              <span className="truncate">{step.label}</span>
            </li>
          );
        })}
      </ol>
      {escalated && (
        <p className="mt-2.5 flex items-center gap-2 rounded-[8px] border border-danger/25 bg-danger-soft px-3 py-2 text-xs font-medium text-danger">
          <AlertTriangle aria-hidden="true" className="size-4 shrink-0" />
          Case escalated — a coordinator must review directly.
        </p>
      )}
    </nav>
  );
}
