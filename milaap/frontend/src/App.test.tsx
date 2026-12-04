import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import type { Health } from './api/health';
import { AppProviders, routes } from './App';

const healthy: Health = {
  status: 'ok',
  version: '0.1.0',
  environment: 'development',
  database: { ok: true, latency_ms: 12.5, error: null },
  llm: {
    provider: 'gemini',
    model: 'gemini-2.5-flash',
    configured: true,
    fallback_model: 'qwen2.5:3b',
  },
  sms_gateway: { configured: false, test_page_enabled: false },
};

const degraded: Health = {
  ...healthy,
  status: 'degraded',
  database: { ok: false, latency_ms: null, error: 'ConnectionRefusedError' },
  llm: { provider: 'gemini', model: null, configured: false, fallback_model: 'qwen2.5:3b' },
};

function healthResponse(body: Health) {
  return new Response(JSON.stringify({ data: body }), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  return render(
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>,
  );
}

describe('start page', () => {
  it('renders every row of a healthy status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(healthResponse(healthy))),
    );

    renderAt('/');

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Reuniting families, verified before anyone is told.',
    );
    expect(screen.getByRole('status')).toHaveTextContent(/checking system status/i);
    expect(await screen.findByRole('heading', { name: 'API healthy' })).toBeInTheDocument();

    const status = screen.getByRole('region', { name: 'System status' });
    expect(within(status).getByText('Database')).toBeInTheDocument();
    expect(within(status).getByText('Connected (12.5 ms)')).toBeInTheDocument();
    expect(within(status).getByText('gemini · gemini-2.5-flash')).toBeInTheDocument();
    expect(within(status).getByText('SMS gateway')).toBeInTheDocument();
    expect(within(status).getByText('Not configured')).toBeInTheDocument();
    expect(within(status).getByText('0.1.0 (development)')).toBeInTheDocument();
  });

  it('renders a degraded status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(healthResponse(degraded))),
    );

    renderAt('/');

    expect(await screen.findByRole('heading', { name: 'API degraded' })).toBeInTheDocument();
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
    expect(screen.getByText('Not configured (fallback qwen2.5:3b)')).toBeInTheDocument();
  });

  it('shows an alert when the API is unreachable and recovers on Try again', async () => {
    const fetchMock = vi.fn<() => Promise<Response>>(() =>
      Promise.reject(new TypeError('Failed to fetch')),
    );
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();

    renderAt('/');

    // The hook retries once before giving up, so allow for the retry delay.
    const alert = await screen.findByRole('alert', {}, { timeout: 5000 });
    expect(alert).toHaveTextContent('API unreachable');
    expect(alert).toHaveTextContent(/could not reach the milaap server/i);

    fetchMock.mockImplementation(() => Promise.resolve(healthResponse(healthy)));
    await user.click(within(alert).getByRole('button', { name: 'Try again' }));

    expect(await screen.findByRole('heading', { name: 'API healthy' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('shows the not-found page for an unknown route, with a link home', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(healthResponse(healthy))),
    );
    const user = userEvent.setup();

    renderAt('/no/such/page');

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
    const link = screen.getByRole('link', { name: 'Back to the start page' });
    expect(link).toHaveAttribute('href', '/');

    await user.click(link);
    expect(
      await screen.findByRole('heading', {
        name: 'Reuniting families, verified before anyone is told.',
      }),
    ).toBeInTheDocument();
  });
});
