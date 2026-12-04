import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Health } from './api/health';
import type { FeatureRoute } from './features/registry';
import { mockFetch, ok, renderApp, testUsers } from './test/render';

const healthy: Health = {
  status: 'ok',
  version: '0.1.0',
  environment: 'test',
  database: { ok: true, latency_ms: 3, error: null },
  llm: { provider: 'scripted', model: null, configured: true, fallback_model: 'qwen2.5:3b' },
  sms_gateway: { configured: false, test_page_enabled: false },
};

describe('App routing', () => {
  it('sends a signed-out visitor to login with the page they wanted', async () => {
    renderApp({ route: '/found?q=ali', user: null });
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('shows the welcome page with system status to a signed-in user', async () => {
    mockFetch({ 'GET /health': () => ok(healthy) });
    renderApp({ route: '/', user: testUsers.coordinator });

    expect(
      await screen.findByRole('heading', { name: 'Welcome, Kamran Coordinator' }),
    ).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: 'API healthy' })).toBeInTheDocument();
  });

  it('shows the not-found page inside the shell, with a link home', async () => {
    mockFetch({ 'GET /health': () => ok(healthy) });
    const { events } = renderApp({ route: '/no/such/page' });

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
    expect(screen.getAllByRole('navigation', { name: 'Main' }).length).toBeGreaterThan(0);
    await events.click(screen.getByRole('link', { name: 'Back to the start page' }));
    expect(await screen.findByRole('heading', { name: /^Welcome,/ })).toBeInTheDocument();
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
