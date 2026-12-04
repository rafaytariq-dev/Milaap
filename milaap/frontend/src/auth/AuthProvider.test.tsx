import { QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { describe, expect, it } from 'vitest';
import { apiRequest } from '../api/client';
import {
  createTestQueryClient,
  fail,
  mockFetch,
  ok,
  renderWithProviders,
  testUsers,
} from '../test/render';
import { useAuth } from './auth-context';
import { AuthProvider } from './AuthProvider';
import { RequireAuth } from './RequireAuth';
import { RequireRole } from './RequireRole';
import { getToken, setToken } from './token-store';

function AuthProbe() {
  const { user, login, logout, sessionExpired } = useAuth();
  return (
    <div>
      <p>user: {user ? user.email : 'none'}</p>
      <p>expired: {String(sessionExpired)}</p>
      <button
        type="button"
        onClick={() => void login('admin@milaap.test', 'pw').catch(() => undefined)}
      >
        log in
      </button>
      <button type="button" onClick={logout}>
        log out
      </button>
    </div>
  );
}

describe('AuthProvider', () => {
  it('logs in, stores the token and exposes the user', async () => {
    const { requests } = mockFetch({
      'POST /auth/login': () =>
        ok({ access_token: 'jwt-1', token_type: 'bearer', expires_in: 60, user: testUsers.admin }),
    });
    const { events } = renderWithProviders(<AuthProbe />, { user: null });

    expect(screen.getByText('user: none')).toBeInTheDocument();
    await events.click(screen.getByRole('button', { name: 'log in' }));

    expect(await screen.findByText('user: admin@milaap.test')).toBeInTheDocument();
    expect(getToken()).toBe('jwt-1');
    expect(requests[0]?.body).toEqual({ email: 'admin@milaap.test', password: 'pw' });
  });

  it('logs out and forgets the token', async () => {
    const { events } = renderWithProviders(<AuthProbe />, { user: testUsers.volunteer });
    expect(screen.getByText('user: volunteer@milaap.test')).toBeInTheDocument();

    await events.click(screen.getByRole('button', { name: 'log out' }));

    expect(screen.getByText('user: none')).toBeInTheDocument();
    expect(getToken()).toBeNull();
  });

  it('signs the user out when any request comes back 401', async () => {
    mockFetch({ 'GET /camps': () => fail(401, 'not_authenticated', 'Sign in to continue.') });
    renderWithProviders(<AuthProbe />, { user: testUsers.admin });

    await act(async () => {
      await apiRequest('/camps').catch(() => undefined);
    });

    expect(screen.getByText('user: none')).toBeInTheDocument();
    expect(screen.getByText('expired: true')).toBeInTheDocument();
    expect(getToken()).toBeNull();
  });

  it('loads the user from /auth/me when only a token is stored', async () => {
    const { requests } = mockFetch({ 'GET /auth/me': () => ok(testUsers.coordinator) });
    renderWithStoredToken('stored-token');

    expect(await screen.findByText('user: coordinator@milaap.test')).toBeInTheDocument();
    expect(requests[0]?.headers.get('Authorization')).toBe('Bearer stored-token');
  });

  it('offers a retry when /auth/me fails for a reason other than the token', async () => {
    const { fetchMock } = mockFetch({
      'GET /auth/me': () => fail(503, 'unavailable', 'The server is busy.'),
    });
    renderWithStoredToken('stored-token', true);

    expect(await screen.findByRole('alert')).toHaveTextContent('The server is busy.');
    mockFetch({ 'GET /auth/me': () => ok(testUsers.admin) });
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('private page')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

function renderWithStoredToken(token: string, guarded = false) {
  setToken(token);
  const router = createMemoryRouter([
    {
      path: '*',
      element: guarded ? (
        <RequireAuth>
          <p>private page</p>
        </RequireAuth>
      ) : (
        <AuthProbe />
      ),
    },
  ]);
  return render(
    <QueryClientProvider client={createTestQueryClient()}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe('RequireAuth', () => {
  it('redirects to /login with the requested page as next', async () => {
    const { router } = renderWithProviders(
      <RequireAuth>
        <p>private</p>
      </RequireAuth>,
      {
        route: '/found?q=ali',
        path: '/found',
        user: null,
        extraRoutes: [{ path: '/login', element: <p>login page</p> }],
      },
    );

    expect(await screen.findByText('login page')).toBeInTheDocument();
    expect(router.state.location.search).toBe(`?next=${encodeURIComponent('/found?q=ali')}`);
    expect(screen.queryByText('private')).toBeNull();
  });

  it('renders children for a signed-in user', () => {
    renderWithProviders(
      <RequireAuth>
        <p>private</p>
      </RequireAuth>,
    );
    expect(screen.getByText('private')).toBeInTheDocument();
  });
});

describe('RequireRole', () => {
  it('denies other roles with an explanation', () => {
    renderWithProviders(
      <RequireRole roles={['admin']}>
        <p>admin only</p>
      </RequireRole>,
      { user: testUsers.coordinator },
    );
    expect(
      screen.getByRole('heading', { name: "You don't have access to this page" }),
    ).toBeInTheDocument();
    expect(screen.queryByText('admin only')).toBeNull();
  });

  it('allows listed roles', () => {
    renderWithProviders(
      <RequireRole roles={['admin', 'coordinator']}>
        <p>staff page</p>
      </RequireRole>,
      { user: testUsers.coordinator },
    );
    expect(screen.getByText('staff page')).toBeInTheDocument();
  });
});
