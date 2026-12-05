import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest, apiRequestPage, toQueryString } from '../../api/client';
import type {
  AgentRun,
  AgentRunDetail,
  CaseDetail,
  CaseFilters,
  CaseInput,
  CaseSummary,
  EnqueuedJob,
  MatchCandidate,
  Message,
  SummaryCounts,
} from './types';

export const caseKeys = {
  all: ['cases'] as const,
  list: (filters: CaseFilters) => ['cases', 'list', filters] as const,
  detail: (id: string) => ['cases', 'detail', id] as const,
  summary: ['cases', 'summary'] as const,
  runs: (id: string) => ['cases', 'runs', id] as const,
  run: (runId: string) => ['runs', runId] as const,
  candidates: (id: string) => ['cases', 'candidates', id] as const,
};
export function useCases(filters: CaseFilters) {
  return useQuery({
    queryKey: caseKeys.list(filters),
    queryFn: ({ signal }) =>
      apiRequestPage<CaseSummary>(`/cases${toQueryString({ ...filters })}`, { signal }),
    placeholderData: keepPreviousData,
  });
}
export function useCase(id: string) {
  return useQuery({
    queryKey: caseKeys.detail(id),
    queryFn: ({ signal }) => apiRequest<CaseDetail>(`/cases/${id}`, { signal }),
  });
}
export function useCaseSummary() {
  return useQuery({
    queryKey: caseKeys.summary,
    queryFn: () => apiRequest<SummaryCounts>('/cases/summary'),
  });
}
function useRefresh(id?: string) {
  const client = useQueryClient();
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: caseKeys.all }),
      ...(id ? [client.invalidateQueries({ queryKey: caseKeys.detail(id) })] : []),
    ]);
}
export function useCreateCase() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (body: CaseInput) => apiRequest<CaseDetail>('/cases', { method: 'POST', body }),
    onSuccess: refresh,
  });
}
export function useUpdateCase(id: string) {
  const refresh = useRefresh(id);
  return useMutation({
    mutationFn: (body: Partial<CaseInput>) =>
      apiRequest<CaseDetail>(`/cases/${id}`, { method: 'PATCH', body }),
    onSuccess: refresh,
  });
}
export function useCloseCase(id: string) {
  const refresh = useRefresh(id);
  return useMutation({
    mutationFn: (reason: string) =>
      apiRequest<CaseDetail>(`/cases/${id}/close`, { method: 'POST', body: { reason } }),
    onSuccess: refresh,
  });
}
export function useSendMessage(id: string) {
  const refresh = useRefresh(id);
  return useMutation({
    mutationFn: (text: string) =>
      apiRequest<Message>(`/cases/${id}/messages`, { method: 'POST', body: { text } }),
    onSuccess: refresh,
  });
}
export function useRevealPhone(id: string) {
  return useMutation({
    mutationFn: () =>
      apiRequest<{ phone: string }>(`/cases/${id}/reveal-phone`, { method: 'POST' }),
  });
}

export function useCaseRuns(id: string) {
  return useQuery({
    queryKey: caseKeys.runs(id),
    queryFn: ({ signal }) => apiRequest<AgentRun[]>(`/cases/${id}/runs`, { signal }),
    enabled: Boolean(id),
  });
}

export function useRunDetail(runId: string | null) {
  return useQuery({
    queryKey: caseKeys.run(runId ?? ''),
    queryFn: ({ signal }) => apiRequest<AgentRunDetail>(`/runs/${runId}`, { signal }),
    enabled: Boolean(runId),
  });
}

export function useCaseCandidates(id: string) {
  return useQuery({
    queryKey: caseKeys.candidates(id),
    queryFn: ({ signal }) => apiRequest<MatchCandidate[]>(`/cases/${id}/candidates`, { signal }),
    enabled: Boolean(id),
  });
}

export function useRerunIntake(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest<EnqueuedJob>(`/cases/${id}/rerun-intake`, { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: caseKeys.runs(id) }),
  });
}

export function useRerunMatch(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest<EnqueuedJob>(`/cases/${id}/rerun-match`, { method: 'POST' }),
    onSuccess: () => client.invalidateQueries({ queryKey: caseKeys.candidates(id) }),
  });
}
