import { useId, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router';
import { useAuth } from '../auth/auth-context';
import { ROLE_LABELS } from '../auth/types';
import { Button, cx } from '../components/ui';
import { featureRoutes, navItemsFor, type FeatureRoute } from '../features/registry';
import { useApprovals } from '../features/approvals/api';

const linkClass = ({ isActive }: { isActive: boolean }) =>
  cx(
    'block rounded-md px-3 py-2 text-sm font-medium',
    isActive ? 'bg-accent-50 text-accent-700' : 'text-ink hover:bg-paper',
  );

/** Header, role-filtered navigation and the page area for every signed-in page. */
export function AppShell({ routes = featureRoutes }: { routes?: readonly FeatureRoute[] }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  // The phone menu stays open only on the page where it was opened, so navigating closes it.
  const [menuOpenOn, setMenuOpenOn] = useState<string | null>(null);
  const menuOpen = menuOpenOn === location.pathname;
  const menuId = useId();

  const items = navItemsFor(user?.role ?? 'volunteer', routes);
  const hasApprovalsNav = Boolean(
    user && user.role !== 'volunteer' && items.some((i) => i.path === '/approvals'),
  );
  const approvalsQuery = useApprovals(hasApprovalsNav);
  const approvalsCount = approvalsQuery.data?.length ?? 0;

  if (!user) return null;

  function signOut() {
    logout();
    void navigate('/login', { replace: true });
  }

  const navLinks = (
    <ul className="flex flex-col gap-1 md:flex-row md:items-center">
      {items.map((item) => (
        <li key={item.path}>
          <NavLink to={item.path} end={item.path === '/'} className={linkClass}>
            {item.label}
            {item.path === '/approvals' && approvalsCount > 0 && (
              <span
                aria-label={`${approvalsCount} pending approvals`}
                className="ml-1.5 inline-flex items-center justify-center rounded-full bg-accent-700 px-1.5 py-0.5 text-xs font-semibold text-white"
              >
                {approvalsCount}
              </span>
            )}
          </NavLink>
        </li>
      ))}
    </ul>
  );

  return (
    <div className="min-h-svh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3 sm:px-6">
          <NavLink to="/" className="text-sm font-semibold tracking-[0.2em] text-accent-700">
            MILAAP
          </NavLink>
          <nav aria-label="Main" className="hidden flex-1 md:block">
            {navLinks}
          </nav>
          <div className="ml-auto hidden items-center gap-3 md:flex">
            <p className="text-right text-sm leading-tight">
              <span className="block font-medium">{user.full_name}</span>
              <span className="block text-ink-muted">{ROLE_LABELS[user.role]}</span>
            </p>
            <Button variant="secondary" onClick={signOut}>
              Sign out
            </Button>
          </div>
          <Button
            variant="secondary"
            className="ml-auto md:hidden"
            aria-expanded={menuOpen}
            aria-controls={menuId}
            onClick={() => {
              setMenuOpenOn(menuOpen ? null : location.pathname);
            }}
          >
            {menuOpen ? 'Close menu' : 'Menu'}
          </Button>
        </div>
        {menuOpen && (
          <div id={menuId} className="border-t border-line px-4 py-3 md:hidden">
            <nav aria-label="Main">{navLinks}</nav>
            <div className="mt-3 flex items-center justify-between gap-3 border-t border-line pt-3">
              <p className="text-sm leading-tight">
                <span className="block font-medium">{user.full_name}</span>
                <span className="block text-ink-muted">{ROLE_LABELS[user.role]}</span>
              </p>
              <Button variant="secondary" onClick={signOut}>
                Sign out
              </Button>
            </div>
          </div>
        )}
      </header>
      <main id="main" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
        <Outlet />
      </main>
    </div>
  );
}
