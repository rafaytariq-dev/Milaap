/**
 * Test helpers: render with QueryClient, router and a signed-in user, and stub `fetch` with
 * per-endpoint handlers.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactElement } from 'react';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { vi } from 'vitest';
import { buildRoutes } from '../App';
import { meQueryKey } from '../auth/auth-context';
import { AuthProvider } from '../auth/AuthProvider';
import { clearToken, setToken } from '../auth/token-store';
import type { CurrentUser, Role } from '../auth/types';
import type { FeatureRoute } from '../features/registry';

export const TEST_CAMP_ID = '11111111-1111-4111-8111-111111111111';

export const testUsers: Record<Role, CurrentUser> = {
  admin: {
    id: 'aaaaaaaa-0000-4000-8000-000000000001',
    email: 'admin@milaap.test',
    full_name: 'Ayesha Admin',
    role: 'admin',
    camp_id: null,
  },
  coordinator: {
    id: 'aaaaaaaa-0000-4000-8000-000000000002',
    email: 'coordinator@milaap.test',
    full_name: 'Kamran Coordinator',
    role: 'coordinator',
    camp_id: null,
  },
  volunteer: {
    id: 'aaaaaaaa-0000-4000-8000-000000000003',
    email: 'volunteer@milaap.test',
    full_name: 'Bilal Volunteer',
    role: 'volunteer',
    camp_id: TEST_CAMP_ID,
  },
};

export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false },
    },
  });
}

export interface RenderOptions {
  /** Initial URL, e.g. `/found?q=ali`. */
  route?: string;
  /** Route pattern for `ui`, e.g. `/found/:id` (default: matches every path). */
  path?: string;
  /** Signed-in user; `null` renders signed out. Default: an admin. */
  user?: CurrentUser | null;
  /** More routes, e.g. the page a form navigates to after success. */
  extraRoutes?: RouteObject[];
}

function signIn(queryClient: QueryClient, user: CurrentUser | null) {
  clearToken();
  if (user) {
    setToken('test-token');
    queryClient.setQueryData(meQueryKey, user);
  }
}

/** Render one component inside every provider the app uses. */
export function renderWithProviders(ui: ReactElement, options: RenderOptions = {}) {
  const { route = '/', path = '*', user = testUsers.admin, extraRoutes = [] } = options;
  const queryClient = createTestQueryClient();
  signIn(queryClient, user);
  const router = createMemoryRouter([...extraRoutes, { path, element: ui }], {
    initialEntries: [route],
  });
  const events = userEvent.setup();
  const result = render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return { ...result, router, queryClient, events };
}

/** Render the whole app (login, shell, guards and the given feature routes) at `route`. */
export function renderApp(
  options: { route?: string; user?: CurrentUser | null; features?: readonly FeatureRoute[] } = {},
) {
  const { route = '/', user = testUsers.admin, features } = options;
  const queryClient = createTestQueryClient();
  signIn(queryClient, user);
  const router = createMemoryRouter(buildRoutes(features), { initialEntries: [route] });
  const events = userEvent.setup();
  const result = render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return { ...result, router, queryClient, events };
}

export interface MockRequest {
  method: string;
  /** Path after the API prefix, e.g. `/found-persons/42`. */
  path: string;
  query: URLSearchParams;
  params: Record<string, string>;
  body: unknown;
  headers: Headers;
}

export interface MockReply {
  status?: number;
  body: unknown;
}

export type MockHandler = (request: MockRequest) => MockReply | Promise<MockReply>;

/** `{ data }` with status 200 (or `status`). */
export function ok(data: unknown, status = 200): MockReply {
  return { status, body: { data } };
}

/** A page: `{ data, meta }`. */
export function page(
  items: unknown[],
  meta: { page?: number; page_size?: number; total?: number } = {},
): MockReply {
  return {
    status: 200,
    body: {
      data: items,
      meta: {
        page: meta.page ?? 1,
        page_size: meta.page_size ?? 20,
        total: meta.total ?? items.length,
      },
    },
  };
}

/** The backend's error envelope. */
export function fail(
  status: number,
  code: string,
  message: string,
  details: unknown = null,
): MockReply {
  return { status, body: { error: { code, message, details } } };
}

const API_PREFIX = '/api/v1';

function matchPath(pattern: string, path: string): Record<string, string> | null {
  const patternParts = pattern.split('/');
  const pathParts = path.split('/');
  if (patternParts.length !== pathParts.length) return null;
  const params: Record<string, string> = {};
  for (const [index, part] of patternParts.entries()) {
    const actual = pathParts[index] ?? '';
    if (part.startsWith(':')) params[part.slice(1)] = decodeURIComponent(actual);
    else if (part !== actual) return null;
  }
  return params;
}

/**
 * Stub `fetch`. Keys are `"METHOD /path"` with optional `:params`, e.g.
 * `{ 'GET /found-persons/:id': ({ params }) => ok(person) }`. Unmatched calls fail with 500
 * `unmocked_request`, so a missing mock shows up as an error state in the test.
 */
export function mockFetch(handlers: Record<string, MockHandler>) {
  const requests: MockRequest[] = [];
  const routes = Object.entries(handlers).map(([key, handler]) => {
    const [method = 'GET', pattern = '/'] = key.split(' ');
    return { method, pattern, handler };
  });

  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(
      typeof input === 'string' ? input : input instanceof URL ? input.href : input.url,
      'http://localhost',
    );
    const method = (init?.method ?? 'GET').toUpperCase();
    const path = url.pathname.startsWith(API_PREFIX)
      ? url.pathname.slice(API_PREFIX.length)
      : url.pathname;
    const body: unknown = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined;
    let reply: MockReply = fail(500, 'unmocked_request', `No mock for ${method} ${path}`);
    for (const route of routes) {
      if (route.method !== method) continue;
      const params = matchPath(route.pattern, path);
      if (!params) continue;
      const request: MockRequest = {
        method,
        path,
        query: url.searchParams,
        params,
        body,
        headers: new Headers(init?.headers),
      };
      requests.push(request);
      reply = await route.handler(request);
      break;
    }
    return new Response(JSON.stringify(reply.body), {
      status: reply.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, requests };
}
