import {
  Bell,
  FolderSearch,
  LayoutDashboard,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings2,
  ShieldCheck,
  Smartphone,
  Users,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router';
import { apiRequestPage, toQueryString } from '../api/client';
import { useHealth } from '../api/health';
import { useAuth } from '../auth/auth-context';
import { ROLE_LABELS } from '../auth/types';
import { Avatar, Badge, Button, cx, Kbd, UrduText } from '../components/ui';
import { useApprovals } from '../features/approvals/api';
import type { CaseSummary } from '../features/cases/types';
import { useEventStream, type StreamEventData } from '../features/cases/useEventStream';
import type { FoundPersonSummary } from '../features/found/types';
import { featureRoutes, navItemsFor, type FeatureRoute } from '../features/registry';

const NAV_ICONS: Record<string, typeof LayoutDashboard> = {
  '/': LayoutDashboard,
  '/approvals': ShieldCheck,
  '/cases': FolderSearch,
  '/found': Users,
  '/admin': Settings2,
  '/test-phone': Smartphone,
};

const ROUTE_TITLES: Array<{ match: (path: string) => boolean; title: string }> = [
  { match: (p) => p === '/', title: 'Desk' },
  { match: (p) => p === '/approvals', title: 'Approvals' },
  { match: (p) => p.startsWith('/matches/'), title: 'Match Card' },
  { match: (p) => p === '/cases/new', title: 'New Report' },
  { match: (p) => p.startsWith('/cases/'), title: 'Case Detail' },
  { match: (p) => p === '/cases', title: 'Cases' },
  { match: (p) => p === '/found/new', title: 'Register Found Person' },
  { match: (p) => p.startsWith('/found/'), title: 'Found Person' },
  { match: (p) => p === '/found', title: 'Found People' },
  { match: (p) => p === '/admin', title: 'Admin & Operations' },
  { match: (p) => p === '/test-phone', title: 'Test Phone' },
];

interface ToastItem {
  id: number;
  title: string;
  tone: 'info' | 'warn' | 'ok' | 'danger';
  href?: string;
}

function SidebarMark({ collapsed }: { collapsed: boolean }) {
  return (
    <div className="flex items-center gap-2.5 overflow-hidden">
      <svg aria-hidden="true" viewBox="0 0 32 32" fill="none" className="size-8 shrink-0">
        <rect width="32" height="32" rx="8" fill="rgba(238, 247, 245, 0.14)" />
        <path
          d="M8.5 20C8.5 14.8 12 11 16 11C20 11 23.5 14.8 23.5 20"
          stroke="#D5ECE7"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
        <circle cx="13" cy="16.5" r="2" fill="#F7F4ED" />
        <circle cx="19" cy="16.5" r="2" fill="#99F6E4" />
      </svg>
      {!collapsed && (
        <div className="flex min-w-0 items-baseline gap-2">
          <span className="text-sm font-semibold tracking-[0.2em] text-white">MILAAP</span>
          <UrduText className="text-sm text-accent-100/85">ملاپ</UrduText>
        </div>
      )}
    </div>
  );
}

/** Persistent shell: collapsible teal sidebar, top bar with global search & live status, mobile bottom nav & toasts. */
export function AppShell({ routes = featureRoutes }: { routes?: readonly FeatureRoute[] }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpenOn, setMenuOpenOn] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchBusy, setSearchBusy] = useState(false);
  const [caseHits, setCaseHits] = useState<CaseSummary[]>([]);
  const [foundHits, setFoundHits] = useState<FoundPersonSummary[]>([]);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const menuOpen = menuOpenOn === location.pathname;
  const menuId = useId();
  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchBoxRef = useRef<HTMLDivElement>(null);
  const toastIdRef = useRef(0);

  const items = navItemsFor(user?.role ?? 'volunteer', routes);
  const hasApprovalsNav = Boolean(
    user && user.role !== 'volunteer' && items.some((i) => i.path === '/approvals'),
  );
  const approvalsQuery = useApprovals(hasApprovalsNav);
  const approvalsCount = approvalsQuery.data?.length ?? 0;
  const healthQuery = useHealth();

  const pageTitle = ROUTE_TITLES.find((r) => r.match(location.pathname))?.title ?? 'Milaap';

  useEffect(() => {
    document.title = `${pageTitle} · Milaap`;
  }, [pageTitle]);

  const pushToast = useCallback(
    (title: string, tone: ToastItem['tone'], href?: string) => {
      const id = ++toastIdRef.current;
      setToasts((prev) => [...prev.slice(-2), { id, title, tone, href }]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 6000);
    },
    [],
  );

  const handleStreamEvent = useCallback(
    (eventName: string, data: StreamEventData) => {
      const role = user?.role;
      if (eventName === 'case.created') {
        pushToast('New missing-person report received', 'info', data.case_id ? `/cases/${data.case_id}` : '/');
      } else if (
        (eventName === 'case.updated' || eventName === 'match.updated') &&
        data.status === 'awaiting_approval' &&
        role !== 'volunteer'
      ) {
        pushToast('Verified match awaiting coordinator approval', 'warn', '/approvals');
      } else if (eventName === 'case.updated' && data.status === 'escalated' && role !== 'volunteer') {
        pushToast('Case escalated for human review', 'danger', data.case_id ? `/cases/${data.case_id}` : '/');
      } else if (eventName === 'reunification.completed') {
        pushToast('Reunification handover completed', 'ok', data.case_id ? `/cases/${data.case_id}` : '/');
      } else if (eventName === 'agent.run' && data.status === 'failed' && role === 'admin') {
        pushToast('Background agent run failed', 'danger', '/admin');
      }
    },
    [pushToast, user?.role],
  );

  const live = useEventStream(undefined, handleStreamEvent);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (
        event.key === '/' &&
        !event.metaKey &&
        !event.ctrlKey &&
        !event.altKey &&
        !(event.target instanceof HTMLInputElement) &&
        !(event.target instanceof HTMLTextAreaElement) &&
        !(event.target instanceof HTMLSelectElement)
      ) {
        event.preventDefault();
        searchInputRef.current?.focus();
      } else if (event.key === 'Escape') {
        setSearchOpen(false);
      }
    }
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
    };
  }, []);

  useEffect(() => {
    function onClickOutside(event: MouseEvent) {
      if (searchBoxRef.current && !searchBoxRef.current.contains(event.target as Node)) {
        setSearchOpen(false);
      }
    }
    document.addEventListener('mousedown', onClickOutside);
    return () => {
      document.removeEventListener('mousedown', onClickOutside);
    };
  }, []);

  useEffect(() => {
    const q = searchTerm.trim();
    if (q.length < 2) {
      setCaseHits([]);
      setFoundHits([]);
      setSearchBusy(false);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setSearchBusy(true);
      void Promise.allSettled([
        apiRequestPage<CaseSummary>(`/cases${toQueryString({ q, page_size: 4 })}`, {
          signal: controller.signal,
        }),
        apiRequestPage<FoundPersonSummary>(`/found-persons${toQueryString({ q, page_size: 4 })}`, {
          signal: controller.signal,
        }),
      ]).then(([casesRes, foundRes]) => {
        if (controller.signal.aborted) return;
        setCaseHits(casesRes.status === 'fulfilled' ? casesRes.value.data : []);
        setFoundHits(foundRes.status === 'fulfilled' ? foundRes.value.data : []);
        setSearchBusy(false);
      });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [searchTerm]);

  if (!user) return null;

  function signOut() {
    logout();
    void navigate('/login', { replace: true });
  }

  const renderNav = (forMobileDrawer = false) => (
    <ul className="flex flex-col gap-1">
      {items.map((item) => {
        const Icon = NAV_ICONS[item.path] ?? FolderSearch;
        const badgeCount = item.path === '/approvals' ? approvalsCount : 0;
        return (
          <li key={item.path}>
            <NavLink
              to={item.path}
              end={item.path === '/'}
              title={collapsed && !forMobileDrawer ? item.label : undefined}
              className={({ isActive }) =>
                cx(
                  'flex min-h-11 items-center gap-3 rounded-[10px] px-3 py-2 text-sm font-medium transition-colors duration-150',
                  forMobileDrawer
                    ? isActive
                      ? 'bg-accent-50 text-accent-700'
                      : 'text-ink hover:bg-paper'
                    : isActive
                      ? 'bg-teal-800 text-white shadow-2xs'
                      : 'text-accent-100/85 hover:bg-teal-900 hover:text-white',
                  collapsed && !forMobileDrawer && 'justify-center px-2',
                )
              }
            >
              <Icon aria-hidden="true" className="size-4 shrink-0" />
              {(!collapsed || forMobileDrawer) && <span className="truncate">{item.label}</span>}
              {badgeCount > 0 && (
                <span
                  aria-label={`${badgeCount} pending approvals`}
                  className={cx(
                    'ml-auto inline-flex min-w-5 items-center justify-center rounded-full px-1.5 py-0.5 text-xs font-semibold tabular-nums',
                    forMobileDrawer
                      ? 'bg-accent-700 text-white'
                      : 'bg-amber-300 text-teal-950',
                  )}
                >
                  {badgeCount}
                </span>
              )}
            </NavLink>
          </li>
        );
      })}
    </ul>
  );

  const mobileQuickNav = items.slice(0, 4);

  return (
    <div className="flex min-h-svh bg-paper text-ink">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:shadow-lg"
      >
        Skip to content
      </a>

      {/* Desktop Left Sidebar */}
      <aside
        className={cx(
          'hidden shrink-0 flex-col border-r border-teal-900 bg-teal-950 text-paper transition-[width] duration-150 md:flex',
          collapsed ? 'w-18' : 'w-64',
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-teal-900 px-4">
          <NavLink to="/" className="min-w-0 rounded-md" aria-label="Milaap Desk">
            <SidebarMark collapsed={collapsed} />
          </NavLink>
          <button
            type="button"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => {
              setCollapsed((c) => !c);
            }}
            className="inline-flex size-8 cursor-pointer items-center justify-center rounded-md text-accent-100/75 hover:bg-teal-900 hover:text-white"
          >
            {collapsed ? (
              <PanelLeftOpen aria-hidden="true" className="size-4" />
            ) : (
              <PanelLeftClose aria-hidden="true" className="size-4" />
            )}
          </button>
        </div>

        <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 py-4">
          {renderNav(false)}
        </nav>

        <div className="border-t border-teal-900 p-3">
          <div className={cx('flex items-center gap-2.5 rounded-[10px] bg-teal-900/60 p-2.5', collapsed && 'justify-center')}>
            <Avatar name={user.full_name} size="sm" className="border-accent-100/20 bg-teal-800 text-white" />
            {!collapsed && (
              <div className="min-w-0 flex-1 leading-tight">
                <p className="truncate text-sm font-medium text-white">{user.full_name}</p>
                <p className="truncate text-xs text-accent-100/75">{ROLE_LABELS[user.role]}</p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={signOut}
            className={cx(
              'mt-2 flex min-h-10 w-full cursor-pointer items-center gap-2.5 rounded-[10px] px-3 py-2 text-sm font-medium text-accent-100/85 transition-colors hover:bg-teal-900 hover:text-white',
              collapsed && 'justify-center px-2',
            )}
          >
            <LogOut aria-hidden="true" className="size-4 shrink-0" />
            {!collapsed && <span>Sign out</span>}
          </button>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur-xs">
          <div className="mx-auto flex h-16 max-w-7xl items-center gap-3 px-4 sm:px-6">
            {/* Mobile Brand */}
            <NavLink
              to="/"
              className="flex items-center gap-2 text-sm font-semibold tracking-[0.2em] text-accent-700 md:hidden"
            >
              MILAAP
            </NavLink>

            {/* Desktop Breadcrumb / Title */}
            <div className="hidden items-center gap-2 text-sm md:flex">
              <span className="font-medium text-ink-muted">Milaap</span>
              <span aria-hidden="true" className="text-line-strong">
                /
              </span>
              <span className="font-semibold text-ink">{pageTitle}</span>
            </div>

            {/* Global Search */}
            <div ref={searchBoxRef} className="relative mx-auto max-w-md flex-1">
              <label htmlFor="global-search" className="sr-only">
                Search cases and found people
              </label>
              <div className="relative flex items-center">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute left-3 size-4 text-ink-muted"
                />
                <input
                  id="global-search"
                  ref={searchInputRef}
                  type="search"
                  value={searchTerm}
                  onFocus={() => {
                    setSearchOpen(true);
                  }}
                  onChange={(e) => {
                    setSearchTerm(e.target.value);
                    setSearchOpen(true);
                  }}
                  placeholder="Search case #, ref #, or name…"
                  className="h-10 w-full rounded-[10px] border border-line bg-paper/70 pr-10 pl-9 text-sm text-ink placeholder:text-ink-muted/75 focus:border-accent-700 focus:bg-surface focus:outline-none"
                />
                {!searchTerm && (
                  <span className="pointer-events-none absolute right-2.5 hidden sm:inline-flex">
                    <Kbd>/</Kbd>
                  </span>
                )}
              </div>

              {searchOpen && searchTerm.trim().length >= 2 && (
                <div
                  role="region"
                  aria-label="Search results"
                  className="absolute top-12 right-0 left-0 z-40 max-h-80 overflow-y-auto rounded-2xl border border-line bg-surface p-2 shadow-xl"
                >
                  {searchBusy ? (
                    <p className="px-3 py-2 text-xs text-ink-muted">Searching…</p>
                  ) : !caseHits.length && !foundHits.length ? (
                    <p className="px-3 py-2 text-xs text-ink-muted">
                      No matching cases or found people.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {caseHits.length > 0 && (
                        <div>
                          <p className="px-3 py-1 text-[11px] font-semibold tracking-wide text-ink-muted uppercase">
                            Missing-person cases
                          </p>
                          <ul>
                            {caseHits.map((c) => (
                              <li key={c.id}>
                                <Link
                                  to={`/cases/${c.id}`}
                                  onClick={() => {
                                    setSearchOpen(false);
                                  }}
                                  className="flex items-center justify-between rounded-lg px-3 py-2 text-sm hover:bg-paper"
                                >
                                  <span className="font-medium text-ink">
                                    <span className="font-semibold text-accent-700 tabular-nums">
                                      {c.case_no}
                                    </span>{' '}
                                    · {c.name || 'Name unknown'}
                                  </span>
                                  <span className="text-xs text-ink-muted">
                                    {c.origin || c.source.toUpperCase()}
                                  </span>
                                </Link>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {foundHits.length > 0 && (
                        <div>
                          <p className="px-3 py-1 text-[11px] font-semibold tracking-wide text-ink-muted uppercase">
                            Found people
                          </p>
                          <ul>
                            {foundHits.map((f) => (
                              <li key={f.id}>
                                <Link
                                  to={`/found/${f.id}`}
                                  onClick={() => {
                                    setSearchOpen(false);
                                  }}
                                  className="flex items-center justify-between rounded-lg px-3 py-2 text-sm hover:bg-paper"
                                >
                                  <span className="font-medium text-ink">
                                    <span className="font-semibold text-accent-700 tabular-nums">
                                      {f.ref_no}
                                    </span>{' '}
                                    · {f.name || 'Name unknown'}
                                  </span>
                                  <span className="text-xs text-ink-muted">{f.camp_name}</span>
                                </Link>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Live Stream & Environment Status */}
            <div className="hidden items-center gap-2 sm:flex">
              {healthQuery.data?.sms_gateway.test_page_enabled && (
                <Badge tone="warn">Test channel</Badge>
              )}
              <span
                role="status"
                className={cx(
                  'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium',
                  live === 'live'
                    ? 'border-ok/25 bg-ok-soft text-ok'
                    : 'border-warn/30 bg-warn-soft text-warn',
                )}
              >
                <span
                  aria-hidden="true"
                  className={cx(
                    'size-1.5 rounded-full',
                    live === 'live' ? 'bg-ok' : 'bg-warn',
                  )}
                />
                {live === 'live' ? 'Live' : 'Reconnecting…'}
              </span>
            </div>

            {/* Mobile Menu Toggle */}
            <Button
              variant="secondary"
              size="sm"
              className="ml-auto md:hidden"
              icon={menuOpen ? <X className="size-4" /> : <Menu className="size-4" />}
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
            <div id={menuId} className="border-t border-line bg-surface px-4 py-3 md:hidden">
              <nav aria-label="Main">{renderNav(true)}</nav>
              <div className="mt-3 flex items-center justify-between gap-3 border-t border-line pt-3">
                <div className="flex items-center gap-2.5 text-sm leading-tight">
                  <Avatar name={user.full_name} size="sm" />
                  <div>
                    <span className="block font-medium">{user.full_name}</span>
                    <span className="block text-xs text-ink-muted">{ROLE_LABELS[user.role]}</span>
                  </div>
                </div>
                <Button variant="secondary" size="sm" onClick={signOut}>
                  Sign out
                </Button>
              </div>
            </div>
          )}
        </header>

        <main
          id="main"
          tabIndex={-1}
          className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 pb-24 sm:px-6 sm:py-8 md:pb-8"
        >
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Quick navigation"
        className="fixed inset-x-0 bottom-0 z-30 grid border-t border-line bg-surface/95 backdrop-blur-xs md:hidden"
        style={{ gridTemplateColumns: `repeat(${mobileQuickNav.length}, minmax(0, 1fr))` }}
      >
        {mobileQuickNav.map((item) => {
          const Icon = NAV_ICONS[item.path] ?? FolderSearch;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                cx(
                  'relative flex min-h-14 flex-col items-center justify-center gap-0.5 px-1 text-[11px] font-medium',
                  isActive ? 'text-accent-700' : 'text-ink-muted',
                )
              }
            >
              <Icon aria-hidden="true" className="size-4" />
              <span className="truncate">{item.label}</span>
              {item.path === '/approvals' && approvalsCount > 0 && (
                <span className="absolute top-1.5 right-4 inline-flex min-w-4 items-center justify-center rounded-full bg-accent-700 px-1 text-[10px] font-bold text-white tabular-nums">
                  {approvalsCount}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      {/* Polite Live Region Toasts */}
      <div
        aria-live="polite"
        className="pointer-events-none fixed right-4 bottom-18 z-40 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2 md:bottom-5"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto flex items-start gap-2.5 rounded-xl border border-line bg-surface p-3.5 text-sm shadow-xl"
          >
            <Bell aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink">{t.title}</p>
              {t.href && (
                <Link
                  to={t.href}
                  className="mt-0.5 inline-block text-xs font-semibold text-accent-700 underline"
                >
                  View
                </Link>
              )}
            </div>
            <button
              type="button"
              aria-label="Dismiss notification"
              onClick={() => {
                setToasts((prev) => prev.filter((item) => item.id !== t.id));
              }}
              className="cursor-pointer rounded p-1 text-ink-muted hover:bg-paper hover:text-ink"
            >
              <X aria-hidden="true" className="size-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
