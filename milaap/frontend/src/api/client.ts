/**
 * The only module that calls `fetch`. Every API response is either `{ data }` or
 * `{ error: { code, message, details } }`; both are normalised here.
 */

const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';

export type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  signal?: AbortSignal;
  token?: string;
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

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, token } = options;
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
  return payload.data as T;
}
