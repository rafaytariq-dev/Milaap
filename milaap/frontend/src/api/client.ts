/**
 * The only module that calls `fetch`. Every API response is either `{ data }` (optionally with
 * `meta` for pages) or `{ error: { code, message, details } }`; both are normalised here.
 *
 * The access token is read from the token store automatically. A 401 from any call except
 * login clears the token and announces that the session expired.
 */

import { clearToken, getToken, notifySessionExpired } from '../auth/token-store';

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ||
  'https://milaap-n2an.onrender.com/api/v1';

export type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  signal?: AbortSignal;
  /** Overrides the stored token for this call. */
  token?: string;
}

export interface PageMeta {
  page: number;
  page_size: number;
  total: number;
}

export interface PageResult<T> {
  data: T[];
  meta: PageMeta;
}

const LOGIN_PATH = '/auth/login';
if (import.meta.env.PROD && !API_BASE_URL.startsWith('https://')) {
  throw new Error('Production API URL must use HTTPS');
}

type QueryValue = string | number | boolean | null | undefined;

/** `?a=1&b=x` from the defined, non-empty values of `params` (or `''` when there are none). */
export function toQueryString(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : '';
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: unknown;
  readonly requestId: string | null;

  constructor(params: {
    code: string;
    status: number;
    message: string;
    details?: unknown;
    requestId?: string | null;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.code = params.code;
    this.status = params.status;
    this.details = params.details ?? null;
    this.requestId = params.requestId ?? null;
  }
}

interface ErrorEnvelope {
  error: { code: string; message: string; details?: unknown };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (!isRecord(value) || !isRecord(value.error)) return false;
  return typeof value.error.code === 'string' && typeof value.error.message === 'string';
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError';
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return (await response.json()) as unknown;
  } catch (error) {
    if (isAbortError(error)) throw error;
    return undefined;
  }
}

async function send(path: string, options: RequestOptions): Promise<Record<string, unknown>> {
  const { method = 'GET', body, signal } = options;
  const token = options.token ?? getToken();
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (isAbortError(error)) throw error;
    throw new ApiError({
      code: 'network_error',
      status: 0,
      message: 'Could not reach the Milaap server. Check your connection and try again.',
    });
  }

  const requestId = response.headers.get('X-Request-ID');
  const payload = await readJson(response);

  if (!response.ok) {
    if (response.status === 401 && path !== LOGIN_PATH && token) {
      clearToken();
      notifySessionExpired();
    }
    if (isErrorEnvelope(payload)) {
      throw new ApiError({
        code: payload.error.code,
        status: response.status,
        message: payload.error.message,
        details: payload.error.details,
        requestId,
      });
    }
    throw new ApiError({
      code: 'http_error',
      status: response.status,
      message: `The server responded with an unexpected error (HTTP ${response.status}).`,
      requestId,
    });
  }

  if (!isRecord(payload) || !('data' in payload)) {
    throw new ApiError({
      code: 'invalid_response',
      status: response.status,
      message: 'The server sent a response the app could not read.',
      requestId,
    });
  }
  return payload;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const payload = await send(path, options);
  return payload.data as T;
}

function isPageMeta(value: unknown): value is PageMeta {
  return (
    isRecord(value) &&
    typeof value.page === 'number' &&
    typeof value.page_size === 'number' &&
    typeof value.total === 'number'
  );
}

/** For paginated endpoints: returns both `data` and `meta`. */
export async function apiRequestPage<T>(
  path: string,
  options: RequestOptions = {},
): Promise<PageResult<T>> {
  const payload = await send(path, options);
  if (!Array.isArray(payload.data) || !isPageMeta(payload.meta)) {
    throw new ApiError({
      code: 'invalid_response',
      status: 200,
      message: 'The server sent a response the app could not read.',
    });
  }
  return { data: payload.data as T[], meta: payload.meta };
}
