import { describe, expect, it, vi } from 'vitest';
import { getToken, onSessionExpired, setToken } from '../auth/token-store';
import { ApiError, apiRequest, apiRequestPage, toQueryString } from './client';

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

function stubFetch(implementation: (...args: Parameters<typeof fetch>) => Promise<Response>) {
  const fetchMock = vi.fn(implementation);
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

async function captureError(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    expect(error).toBeInstanceOf(ApiError);
    return error as ApiError;
  }
  throw new Error('Expected the request to fail');
}

describe('apiRequest', () => {
  it('unwraps the data field on success', async () => {
    const fetchMock = stubFetch(() => Promise.resolve(jsonResponse({ data: { status: 'ok' } })));

    await expect(apiRequest('/health')).resolves.toEqual({ status: 'ok' });

    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe('/api/v1/health');
    expect(init?.method).toBe('GET');
    expect(new Headers(init?.headers).get('Accept')).toBe('application/json');
    expect(new Headers(init?.headers).has('Authorization')).toBe(false);
  });

  it('sends a JSON body and a bearer token', async () => {
    const fetchMock = stubFetch(() => Promise.resolve(jsonResponse({ data: { id: 7 } }, 201)));

    await apiRequest('/cases', { method: 'POST', body: { name: 'Ayesha' }, token: 'tok-123' });

    const [, init] = fetchMock.mock.calls[0] ?? [];
    const headers = new Headers(init?.headers);
    expect(init?.method).toBe('POST');
    expect(init?.body).toBe(JSON.stringify({ name: 'Ayesha' }));
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(headers.get('Authorization')).toBe('Bearer tok-123');
  });

  it('turns an error envelope into an ApiError', async () => {
    stubFetch(() =>
      Promise.resolve(
        jsonResponse(
          {
            error: {
              code: 'validation_error',
              message: 'The request is not valid.',
              details: [{ field: 'limit', message: 'Input should be a valid integer' }],
            },
          },
          422,
          { 'X-Request-ID': 'req-42' },
        ),
      ),
    );

    const error = await captureError(apiRequest('/cases'));

    expect(error.code).toBe('validation_error');
    expect(error.status).toBe(422);
    expect(error.message).toBe('The request is not valid.');
    expect(error.details).toEqual([{ field: 'limit', message: 'Input should be a valid integer' }]);
    expect(error.requestId).toBe('req-42');
  });

  it('reports a network failure as network_error', async () => {
    stubFetch(() => Promise.reject(new TypeError('Failed to fetch')));

    const error = await captureError(apiRequest('/health'));

    expect(error.code).toBe('network_error');
    expect(error.status).toBe(0);
    expect(error.message).toMatch(/could not reach the milaap server/i);
  });

  it('reports a success response without data as invalid_response', async () => {
    stubFetch(() => Promise.resolve(jsonResponse({ status: 'ok' })));

    const error = await captureError(apiRequest('/health'));

    expect(error.code).toBe('invalid_response');
    expect(error.status).toBe(200);
  });

  it('reports a non-JSON error page as http_error', async () => {
    stubFetch(() =>
      Promise.resolve(
        new Response('<html><body>Bad Gateway</body></html>', {
          status: 502,
          headers: { 'Content-Type': 'text/html' },
        }),
      ),
    );

    const error = await captureError(apiRequest('/health'));

    expect(error.code).toBe('http_error');
    expect(error.status).toBe(502);
    expect(error.message).toContain('502');
  });

  it('re-throws AbortError unchanged', async () => {
    const abort = new DOMException('The operation was aborted.', 'AbortError');
    stubFetch(() => Promise.reject(abort));

    await expect(apiRequest('/health')).rejects.toBe(abort);
  });
});

describe('apiRequest with the token store', () => {
  it('sends the stored token automatically', async () => {
    setToken('stored-jwt');
    const fetchMock = stubFetch(() => Promise.resolve(jsonResponse({ data: {} })));

    await apiRequest('/auth/me');

    const [, init] = fetchMock.mock.calls[0] ?? [];
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer stored-jwt');
  });

  it('clears the token and announces expiry on a 401', async () => {
    setToken('stale-jwt');
    const listener = vi.fn();
    const unsubscribe = onSessionExpired(listener);
    stubFetch(() =>
      Promise.resolve(
        jsonResponse({ error: { code: 'not_authenticated', message: 'Sign in.' } }, 401),
      ),
    );

    const error = await captureError(apiRequest('/camps'));

    expect(error.code).toBe('not_authenticated');
    expect(getToken()).toBeNull();
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
  });

  it('does not treat a failed login as an expired session', async () => {
    setToken('existing-jwt');
    const listener = vi.fn();
    const unsubscribe = onSessionExpired(listener);
    stubFetch(() =>
      Promise.resolve(
        jsonResponse({ error: { code: 'invalid_credentials', message: 'Wrong.' } }, 401),
      ),
    );

    await captureError(apiRequest('/auth/login', { method: 'POST', body: {} }));

    expect(listener).not.toHaveBeenCalled();
    expect(getToken()).toBe('existing-jwt');
    unsubscribe();
  });
});

describe('apiRequestPage', () => {
  it('returns data and meta', async () => {
    stubFetch(() =>
      Promise.resolve(
        jsonResponse({ data: [{ id: 1 }], meta: { page: 2, page_size: 1, total: 5 } }),
      ),
    );
    await expect(apiRequestPage('/users?page=2')).resolves.toEqual({
      data: [{ id: 1 }],
      meta: { page: 2, page_size: 1, total: 5 },
    });
  });

  it('rejects a response without meta', async () => {
    stubFetch(() => Promise.resolve(jsonResponse({ data: [] })));
    const error = await captureError(apiRequestPage('/users'));
    expect(error.code).toBe('invalid_response');
  });
});

describe('toQueryString', () => {
  it('keeps defined, non-empty values only', () => {
    expect(
      toQueryString({ q: 'ali khan', page: 2, is_minor: true, camp_id: '', x: undefined }),
    ).toBe('?q=ali+khan&page=2&is_minor=true');
    expect(toQueryString({ q: null })).toBe('');
  });
});
