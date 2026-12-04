import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { useAuth } from './auth-context';
import type { Role } from './types';

/** Renders `children` only for the given roles; others see an access-denied message. */
export function RequireRole({ roles, children }: { roles: readonly Role[]; children: ReactNode }) {
  const { user } = useAuth();
  if (user && roles.includes(user.role)) return children;
  return (
    <div className="flex flex-col gap-3 py-8">
      <h1 className="text-2xl font-semibold">You don&apos;t have access to this page</h1>
      <p className="text-ink-muted">
        Your account&apos;s role does not include this page. Ask an administrator if you need it.
      </p>
      <p>
        <Link to="/" className="font-medium text-accent-700 underline underline-offset-4">
          Go to the start page
        </Link>
      </p>
    </div>
  );
}
