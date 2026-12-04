import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router';
import { ErrorState } from '../components/ui';
import { useAuth } from './auth-context';

/** Renders `children` for a signed-in user; otherwise redirects to `/login?next=<here>`. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, isLoading, loadError, retry } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div role="status" className="grid min-h-svh place-items-center text-ink-muted">
        Signing you in…
      </div>
    );
  }
  if (loadError) {
    return (
      <div className="mx-auto max-w-lg px-4 py-16">
        <ErrorState
          title="Could not load your account"
          message={loadError.message}
          onRetry={retry}
        />
      </div>
    );
  }
  if (!user) {
    const next = `${location.pathname}${location.search}`;
    const query = next === '/' ? '' : `?next=${encodeURIComponent(next)}`;
    return <Navigate to={`/login${query}`} replace />;
  }
  return children;
}
