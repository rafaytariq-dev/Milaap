import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { FeatureRoute } from './features/registry';
import { mockFetch, ok, page, renderApp, testUsers } from './test/render';

function mockDesk() {
  mockFetch({
    'GET /cases/summary': () => ok({ by_status: {}, created_today: 0 }),
    'GET /cases': () => page([]),
  });
}

describe('App routing', () => {
  it('sends a signed-out visitor to login with the page they wanted', async () => {
    renderApp({ route: '/found?q=ali', user: null });
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('shows the live case desk to a signed-in user', async () => {
    mockDesk();
    renderApp({ route: '/', user: testUsers.coordinator });

    expect(await screen.findByRole('heading', { name: 'Desk' })).toBeInTheDocument();
    expect(screen.getByText('New reports (0)')).toBeInTheDocument();
  });

  it('shows the not-found page inside the shell, with a link home', async () => {
    mockDesk();
    const { events } = renderApp({ route: '/no/such/page' });

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
    expect(screen.getAllByRole('navigation', { name: 'Main' }).length).toBeGreaterThan(0);
    await events.click(screen.getByRole('link', { name: 'Back to the start page' }));
    expect(await screen.findByRole('heading', { name: 'Desk' })).toBeInTheDocument();
  });

  it('wraps routes that declare roles in RequireRole', async () => {
    const features: FeatureRoute[] = [
      { path: '/', element: <h1>Home</h1> },
      {
        path: '/secret',
        element: <h1>Secret admin page</h1>,
        roles: ['admin'],
        nav: { label: 'Secret', order: 1 },
      },
    ];
    renderApp({ route: '/secret', user: testUsers.volunteer, features });

    expect(
      await screen.findByRole('heading', { name: "You don't have access to this page" }),
    ).toBeInTheDocument();
    expect(screen.queryByText('Secret admin page')).not.toBeInTheDocument();
    const nav = screen.getAllByRole('navigation', { name: 'Main' })[0];
    expect(nav && within(nav).queryByRole('link', { name: 'Secret' })).toBeNull();
  });

  it('lets an allowed role open a role-restricted route', async () => {
    const features: FeatureRoute[] = [
      { path: '/secret', element: <h1>Secret admin page</h1>, roles: ['admin'] },
    ];
    renderApp({ route: '/secret', user: testUsers.admin, features });
    expect(await screen.findByRole('heading', { name: 'Secret admin page' })).toBeInTheDocument();
  });
});
