import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest, apiRequestPage, toQueryString } from '../../api/client';
import type {
  CaseDetail,
  CaseFilters,
  CaseInput,
  CaseSummary,
  Message,
  SummaryCounts,
} from './types';

export const caseKeys = {
  all: ['cases'] as const,
  list: (filters: CaseFilters) => ['cases', 'list', filters] as const,
  detail: (id: string) => ['cases', 'detail', id] as const,
  summary: ['cases', 'summary'] as const,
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
