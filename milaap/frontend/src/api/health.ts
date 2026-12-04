import { useQuery } from '@tanstack/react-query';
import { apiRequest } from './client';

/** Mirrors `Health` in backend/app/api/v1/health.py. */
export interface Health {
  status: 'ok' | 'degraded';
  version: string;
  environment: string;
  database: {
    ok: boolean;
    latency_ms: number | null;
    error: string | null;
  };
  llm: {
    provider: string;
    model: string | null;
    configured: boolean;
    fallback_model: string;
  };
  sms_gateway: {
    configured: boolean;
    test_page_enabled: boolean;
  };
}

export function fetchHealth(signal?: AbortSignal): Promise<Health> {
  return apiRequest<Health>('/health', { signal });
}

export const healthQueryKey = ['health'] as const;

export function useHealth() {
  return useQuery({
    queryKey: healthQueryKey,
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: 30_000,
    retry: 1,
  });
}
