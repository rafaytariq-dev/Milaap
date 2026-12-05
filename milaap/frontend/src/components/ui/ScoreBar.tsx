import { cx } from './cx';

export function ScoreBar({
  score,
  label,
  className,
}: {
  score: number;
  label?: string;
  className?: string;
}) {
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  const barTone = pct >= 75 ? 'bg-accent-600' : pct >= 45 ? 'bg-warn' : 'bg-ink-muted/60';
  return (
    <div className={cx('flex items-center gap-2.5', className)}>
      <div
        className="h-2 flex-1 overflow-hidden rounded-full bg-stone"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label ?? `Match score ${pct}%`}
      >
        <div className={cx('h-full rounded-full transition-all duration-150', barTone)} style={{ width: `${pct}%` }} />
      </div>
      <span className="w-10 text-right text-xs font-semibold text-ink tabular-nums">{pct}%</span>
    </div>
  );
}

export function ScoreRing({ score, size = 56 }: { score: number; size?: number }) {
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  const stroke = 5;
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const dash = (pct / 100) * circ;
  const strokeColor = pct >= 75 ? 'stroke-accent-600' : pct >= 45 ? 'stroke-warn' : 'stroke-ink-muted';

  return (
    <div
      className="relative inline-flex shrink-0 items-center justify-center"
      style={{ width: size, height: size }}
      aria-label={`Match score ${pct}%`}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true" className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} className="stroke-stone" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          strokeWidth={stroke}
          strokeDasharray={`${dash} ${circ}`}
          strokeLinecap="round"
          className={strokeColor}
        />
      </svg>
      <span className="absolute text-xs font-bold text-ink tabular-nums">{pct}%</span>
    </div>
  );
}
