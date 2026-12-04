import { cx } from './cx';

/** Placeholder bars while content loads; announced once as a status to screen readers. */
export function Skeleton({
  lines = 3,
  label = 'Loading…',
  className,
}: {
  lines?: number;
  label?: string;
  className?: string;
}) {
  return (
    <div role="status" className={cx('flex flex-col gap-3', className)}>
      <span className="sr-only">{label}</span>
      {Array.from({ length: lines }, (_, index) => (
        <div
          key={index}
          aria-hidden="true"
          className={cx(
            'h-4 animate-pulse rounded bg-line',
            index === lines - 1 && lines > 1 ? 'w-2/3' : 'w-full',
          )}
        />
      ))}
    </div>
  );
}
