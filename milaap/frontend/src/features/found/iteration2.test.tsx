import { screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import {
  fail,
  mockFetch,
  ok,
  page,
  renderApp,
  renderWithProviders,
  testUsers,
} from '../../test/render';
import { AdminPage } from '../admin/AdminPage';
import { FoundDetailPage } from './FoundDetailPage';
import { FoundListPage } from './FoundListPage';
import { RegisterFoundPage } from './RegisterFoundPage';

const camp = {
  id: '11111111-1111-4111-8111-111111111111',
  name: 'Dadu camp',
  district: 'Dadu',
  address_text: null,
  created_at: '2026-12-05T10:00:00Z',
  updated_at: '2026-12-05T10:00:00Z',
};
const summary = {
  id: '22222222-2222-4222-8222-222222222222',
  ref_no: 'FP-0001',
  name: 'Ali',
  approx_age: 9,
  age_is_estimate: true,
  sex: 'male',
  is_minor: true,
  status: 'in_care',
  camp_id: camp.id,
  camp_name: camp.name,
  created_at: '2026-12-05T10:00:00Z',
};
const detail = {
  ...summary,
  stated_village: 'Johi',
  stated_district: 'Dadu',
  clothing: 'Blue shirt',
  marks: 'Scar',
  notes: null,
  expires_at: null,
  updated_at: summary.created_at,
  registered_by: testUsers.admin.id,
  registered_by_name: testUsers.admin.full_name,
  facts: [
    {
      id: '33333333-3333-4333-8333-333333333333',
      topic: "Younger sister's name",
      created_at: summary.created_at,
    },
  ],
};

describe('Iteration 2 registry pages', () => {
  it('shows loading, empty, no-results, and retryable error list states', async () => {
    let release: ((value: ReturnType<typeof page>) => void) | undefined;
    mockFetch({
      'GET /camps': () => ok([camp]),
      'GET /found-persons': () =>
        new Promise((resolve) => {
          release = resolve;
        }),
    });
    const loading = renderWithProviders(<FoundListPage />, { route: '/found', path: '/found' });
    expect(screen.getByRole('status')).toHaveTextContent('Loading found people');
    release?.(page([]));
    expect(await screen.findByText('No one registered yet')).toBeInTheDocument();
    loading.unmount();

    mockFetch({ 'GET /camps': () => ok([camp]), 'GET /found-persons': () => page([]) });
    const noResults = renderWithProviders(<FoundListPage />, {
      route: '/found?q=nobody',
      path: '/found',
    });
    expect(await screen.findByText('No results for this search')).toBeInTheDocument();
    noResults.unmount();

    let attempts = 0;
    mockFetch({
      'GET /camps': () => ok([camp]),
      'GET /found-persons': () =>
        ++attempts === 1 ? fail(503, 'unavailable', 'Try later') : page([summary]),
    });
    const { events } = renderWithProviders(<FoundListPage />, { route: '/found', path: '/found' });
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load found people.');
    await events.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('link', { name: 'FP-0001' })).toBeInTheDocument();
  });

  it('renders data and updates the URL after a debounced search', async () => {
    const { requests } = mockFetch({
      'GET /camps': () => ok([camp]),
      'GET /found-persons': () => page([summary]),
    });
    const { events, router } = renderWithProviders(<FoundListPage />, {
      route: '/found',
      path: '/found',
    });
    expect(await screen.findByRole('link', { name: 'FP-0001' })).toBeInTheDocument();
    await events.type(screen.getByLabelText('Search'), 'Mohd');
    await waitFor(() => {
      expect(router.state.location.search).toContain('q=Mohd');
    });
    await waitFor(() => {
      expect(requests.some((request) => request.query.get('q') === 'Mohd')).toBe(true);
    });
  });

  it('requires a private fact when registering a child and masks answers', async () => {
    mockFetch({
      'GET /camps': () => ok([camp]),
      'GET /found-persons/fact-topics': () => ok(["Younger sister's name"]),
    });
    const { events } = renderWithProviders(<RegisterFoundPage />, {
      route: '/found/new',
      path: '/found/new',
      user: testUsers.admin,
    });
    await events.type(screen.getByLabelText('Name'), 'Ali');
    await events.type(screen.getByLabelText('Age (years)'), '9');
    await events.selectOptions(screen.getByLabelText(/^Camp/), camp.id);
    await events.click(screen.getByRole('button', { name: 'Register person' }));
    expect(
      await screen.findByText('A child must have at least one private fact.'),
    ).toBeInTheDocument();
    await events.click(screen.getByRole('button', { name: 'Add private fact' }));
    expect(screen.getByLabelText('Fact 1 answer')).toHaveAttribute('type', 'password');
    await events.click(screen.getByRole('button', { name: 'Show answer' }));
    expect(screen.getByLabelText('Fact 1 answer')).toHaveAttribute('type', 'text');
  });

  it('hides the camp filter and shows the fixed assigned camp for volunteers', async () => {
    mockFetch({
      'GET /camps': () => ok([camp]),
      'GET /found-persons': () => page([]),
      'GET /found-persons/fact-topics': () => ok([]),
    });
    const list = renderWithProviders(<FoundListPage />, {
      route: '/found',
      path: '/found',
      user: testUsers.volunteer,
    });
    expect(await screen.findByText('No one registered yet')).toBeInTheDocument();
    expect(screen.queryByLabelText(/^Camp/)).not.toBeInTheDocument();
    list.unmount();
    renderWithProviders(<RegisterFoundPage />, {
      route: '/found/new',
      path: '/found/new',
      user: testUsers.volunteer,
    });
    expect(await screen.findByText(/Dadu camp \(fixed for your account\)/)).toBeInTheDocument();
  });

  it('shows fact topics but never a private answer', async () => {
    mockFetch({
      'GET /found-persons/fact-topics': () => ok([]),
      'GET /found-persons/:id': () => ok(detail),
    });
    renderWithProviders(<FoundDetailPage />, { route: `/found/${detail.id}`, path: '/found/:id' });
    expect(await screen.findByText("Younger sister's name")).toBeInTheDocument();
    expect(screen.getByText('Answer stored securely')).toBeInTheDocument();
    expect(screen.queryByText('Sana')).not.toBeInTheDocument();
  });

  it('requires an audit note before changing status', async () => {
    mockFetch({
      'GET /found-persons/fact-topics': () => ok([]),
      'GET /found-persons/:id': () => ok(detail),
    });
    const { events } = renderWithProviders(<FoundDetailPage />, {
      route: `/found/${detail.id}`,
      path: '/found/:id',
    });
    await events.click(await screen.findByRole('button', { name: 'Change status' }));
    const dialog = screen.getByRole('dialog', { name: 'Change status' });
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Enter a note.');
  });

  it('requires a camp when creating a volunteer', async () => {
    mockFetch({ 'GET /camps': () => ok([camp]), 'GET /users': () => page([]) });
    const { events } = renderWithProviders(<AdminPage />, { route: '/admin', path: '/admin' });
    await events.click(await screen.findByRole('tab', { name: 'Users' }));
    await events.click(screen.getByRole('button', { name: 'Create user' }));
    await events.type(screen.getByLabelText('Email'), 'new@milaap.test');
    await events.type(screen.getByLabelText('Full name'), 'New Volunteer');
    await events.type(screen.getByLabelText('Temporary password'), 'long-password-123');
    await events.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Create user' }),
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('Choose a camp');
  });

  it('places a duplicate-email server error on the email field', async () => {
    mockFetch({
      'GET /camps': () => ok([camp]),
      'GET /users': () => page([]),
      'POST /users': () => fail(409, 'email_taken', 'Email already exists'),
    });
    const { events } = renderWithProviders(<AdminPage />, { route: '/admin', path: '/admin' });
    await events.click(await screen.findByRole('tab', { name: 'Users' }));
    await events.click(screen.getByRole('button', { name: 'Create user' }));
    const dialog = screen.getByRole('dialog', { name: 'Create user' });
    await events.type(within(dialog).getByLabelText('Email'), 'used@milaap.test');
    await events.type(within(dialog).getByLabelText('Full name'), 'Used Address');
    await events.selectOptions(within(dialog).getByLabelText(/^Camp/), camp.id);
    await events.type(within(dialog).getByLabelText('Temporary password'), 'long-password-123');
    await events.click(within(dialog).getByRole('button', { name: 'Create user' }));
    expect(await within(dialog).findByText('This email is already in use.')).toBeInTheDocument();
    expect(within(dialog).getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true');
  });

  it('shows Admin navigation only to administrators', async () => {
    mockFetch({
      'GET /cases/summary': () => ok({ by_status: {}, created_today: 0 }),
      'GET /cases': () => page([]),
    });
    const admin = renderApp({ route: '/', user: testUsers.admin });
    expect(await screen.findByRole('link', { name: 'Admin' })).toBeInTheDocument();
    admin.unmount();
    renderApp({ route: '/', user: testUsers.volunteer });
    expect(await screen.findByRole('heading', { name: 'Desk' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument();
  });
});
