import { Link, type LinkProps } from 'react-router';
import { cx } from '../../components/ui';

/** A link styled like the kit's primary or secondary Button. */
export function LinkButton({
  variant = 'primary',
  className,
  ...props
}: LinkProps & { variant?: 'primary' | 'secondary' }) {
  return (
    <Link
      className={cx(
        'inline-flex min-h-10 items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-medium',
        variant === 'primary'
          ? 'bg-accent-600 text-white hover:bg-accent-700'
          : 'border border-line bg-surface text-ink hover:bg-paper',
        className,
      )}
      {...props}
    />
  );
}
