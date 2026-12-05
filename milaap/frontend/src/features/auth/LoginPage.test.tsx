import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { fail, mockFetch, ok, renderWithProviders, testUsers } from '../../test/render';
import { LoginPage, safeNext } from './LoginPage';

function renderLogin(route = '/login') {
  return renderWithProviders(<LoginPage />, {
    route,
    path: '/login',
    user: null,
    extraRoutes: [
      { path: '/', element: <h1>Start page</h1> },
      { path: '/found', element: <h1>Found people</h1> },
    ],
  });
}

const loginOk = () =>
  ok({ access_token: 'jwt', token_type: 'bearer', expires_in: 60, user: testUsers.volunteer });

describe('LoginPage', () => {
  it('validates both fields before calling the server', async () => {
    const { fetchMock } = mockFetch({ 'POST /auth/login': loginOk });
    const { events } = renderLogin();

    await events.click(screen.getByRole('button', { name: 'Sign in' }));

    const email = screen.getByLabelText('Email');
    expect(email).toHaveAccessibleDescription('Enter your email address.');
    expect(email).toHaveAttribute('aria-invalid', 'true');
    expect(email).toHaveFocus();
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('Enter your password.');

    await events.type(email, 'not-an-email');
    await events.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(email).toHaveAccessibleDescription('Enter a valid email address.');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows the server's message when sign-in fails", async () => {
    mockFetch({
      'POST /auth/login': () =>
        fail(401, 'invalid_credentials', 'The email or password is incorrect.'),
    });
    const { events } = renderLogin();

    await events.type(screen.getByLabelText('Email'), 'desk@milaap.test');
    await events.type(screen.getByLabelText('Password'), 'wrong-password');
    await events.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The email or password is incorrect.',
    );
  });

  it('signs in and goes to the page in next', async () => {
    const { requests } = mockFetch({ 'POST /auth/login': loginOk });
    const { events } = renderLogin(`/login?next=${encodeURIComponent('/found')}`);

    await events.type(screen.getByLabelText('Email'), '  Desk@Milaap.test ');
    await events.type(screen.getByLabelText('Password'), 'right-password');
    await events.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('heading', { name: 'Found people' })).toBeInTheDocument();
    expect(requests[0]?.body).toEqual({ email: 'Desk@Milaap.test', password: 'right-password' });
  });

  it('toggles password visibility with accessible button state', async () => {
    const { events } = renderLogin();
    const password = screen.getByLabelText('Password');
    expect(password).toHaveAttribute('type', 'password');

    const toggle = screen.getByRole('button', { name: 'Show password' });
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    await events.click(toggle);

    expect(password).toHaveAttribute('type', 'text');
    expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('never redirects off-site', () => {
    expect(safeNext(null)).toBe('/');
    expect(safeNext('https://evil.example')).toBe('/');
    expect(safeNext('//evil.example')).toBe('/');
    expect(safeNext('/\\evil.example')).toBe('/');
    expect(safeNext('/found?q=ali')).toBe('/found?q=ali');
  });
});
