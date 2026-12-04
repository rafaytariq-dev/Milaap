import type { ReactNode } from 'react';
import { Button } from './Button';

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
  retrying = false,
}: {
  title?: ReactNode;
  message: ReactNode;
  onRetry?: () => void;
  retrying?: boolean;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-2 rounded-lg border border-danger/30 bg-danger/5 p-4 sm:p-6"
    >
      <h2 className="text-lg font-semibold text-danger">{title}</h2>
      <p className="text-ink">{message}</p>
      {onRetry && (
        <Button
          variant="secondary"
          onClick={onRetry}
          loading={retrying}
          loadingText="Trying again…"
          className="mt-2"
        >
          Try again
        </Button>
      )}
    </div>
  );
}
