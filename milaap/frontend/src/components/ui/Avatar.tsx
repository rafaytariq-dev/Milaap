import { cx } from './cx';

export function Avatar({
  name,
  fallback = '?',
  size = 'md',
  className,
}: {
  name?: string | null;
  fallback?: string;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}) {
  const initials = (name ?? '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? '')
    .join('');
  const text = initials || fallback;
  const sizeCls =
    size === 'sm' ? 'size-8 text-xs' : size === 'lg' ? 'size-12 text-base' : 'size-10 text-sm';

  return (
    <span
      aria-hidden="true"
      className={cx(
        'inline-flex shrink-0 items-center justify-center rounded-full border border-accent-100 bg-accent-50 font-semibold text-accent-700',
        sizeCls,
        className,
      )}
    >
      {text}
    </span>
  );
}
