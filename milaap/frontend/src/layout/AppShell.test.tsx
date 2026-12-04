import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { FeatureRoute } from '../features/registry';
import { navItemsFor } from '../features/registry';
import { renderApp, testUsers } from '../test/render';
import { getToken } from '../auth/token-store';

const features: FeatureRoute[] = [
  { path: '/', element: <h1>Home page</h1>, nav: { label: 'Home', order: 0 } },
  { path: '/cases', element: <h1>Cases</h1>, nav: { label: 'Cases', order: 20 } },
  {
    path: '/found',
    element: <h1>Found</h1>,
    roles: ['admin', 'coordinator', 'volunteer'],
    nav: { label: 'Found people', order: 30 },
  },
  { path: '/admin', element: <h1>Admin</h1>, roles: ['admin'], nav: { label: 'Admin', order: 90 } },
  { path: '/hidden', element: <h1>Hidden</h1> },
];

function navLabels() {
  const [nav] = screen.getAllByRole('navigation', { name: 'Main' });
  if (!nav) throw new Error('No main navigation');
  return within(nav)
    .getAllByRole('link')
    .map((link) => link.textContent);
}

describe('AppShell', () => {
  it('shows only the nav items allowed for the role, in order', () => {
    renderApp({ user: testUsers.volunteer, features });
    expect(navLabels()).toEqual(['Home', 'Cases', 'Found people']);
  });

  it('shows Admin to admins', () => {
    renderApp({ user: testUsers.admin, features });
    expect(navLabels()).toEqual(['Home', 'Cases', 'Found people', 'Admin']);
    expect(screen.getAllByText('Ayesha Admin').length).toBeGreaterThan(0);
  });

  it('opens the phone menu with a labelled toggle', async () => {
    const { events } = renderApp({ user: testUsers.coordinator, features });
    const toggle = screen.getByRole('button', { name: 'Menu' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');

    await events.click(toggle);

    expect(screen.getByRole('button', { name: 'Close menu' })).toHaveAttribute(
      'aria-expanded',
      'true',
    );
    expect(screen.getAllByRole('navigation', { name: 'Main' })).toHaveLength(2);
  });

  it('signs out and returns to login', async () => {
    const { events } = renderApp({ user: testUsers.coordinator, features });
    const [signOut] = screen.getAllByRole('button', { name: 'Sign out' });
    if (!signOut) throw new Error('No sign-out button');

    await events.click(signOut);

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(getToken()).toBeNull();
  });

  it('navItemsFor sorts by order and filters by role', () => {
    expect(navItemsFor('coordinator', features).map((item) => item.path)).toEqual([
      '/',
      '/cases',
      '/found',
    ]);
  });
});
