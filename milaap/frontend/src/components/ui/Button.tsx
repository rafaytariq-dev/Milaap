import type { ComponentProps, ReactNode } from 'react';
import { cx } from './cx';

export type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost';
export type ButtonSize = 'sm' | 'md' | 'lg';

const variantClass: Record<ButtonVariant, string> = {
  primary: 'bg-accent-600 text-white hover:bg-accent-700 border border-transparent shadow-xs',
  secondary: 'bg-surface text-ink border border-line-strong hover:bg-stone/60',
  danger: 'bg-danger-solid text-white hover:brightness-95 border border-transparent shadow-xs',
  ghost: 'bg-transparent text-accent-700 border border-transparent hover:bg-accent-50',
};

const sizeClass: Record<ButtonSize, string> = {
  sm: 'min-h-9 rounded-[6px] px-3 py-1.5 text-xs',
  md: 'min-h-10 rounded-[10px] px-4 py-2 text-sm',
  lg: 'min-h-11 rounded-[10px] px-5 py-2.5 text-sm',
};

export interface ButtonProps extends ComponentProps<'button'> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: ReactNode;
  /** Shows a spinner, sets `aria-busy` and disables the button. */
  loading?: boolean;
  /** Replaces the label while loading, e.g. "Saving…". */
  loadingText?: string;
}

export function Button({
  variant = 'primary',
  size = 'md',
  icon,
  loading = false,
  loadingText,
  disabled,
  className,
  children,
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(
        'inline-flex cursor-pointer items-center justify-center gap-2 font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60',
        variantClass[variant],
        sizeClass[size],
        className,
      )}
      {...props}
    >
      {loading ? (
        <span
          aria-hidden="true"
          className="inline-block size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      ) : (
        icon && <span aria-hidden="true">{icon}</span>
      )}
      {loading && loadingText ? loadingText : children}
    </button>
  );
}
