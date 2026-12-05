import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest } from '../../api/client';
import type {
  ApprovalQueueItem,
  MatchCard,
  MatchDecisionInput,
  MatchDecisionOut,
  ReunificationActionOut,
  ReunificationStatus,
  ReunificationSummary,
  VerificationTimelineItem,
} from './types';

export function useApprovals(enabled = true) {
  return useQuery({
    queryKey: ['approvals'],
    enabled,
    queryFn: () => apiRequest<ApprovalQueueItem[]>('/approvals'),
  });
}

export function useMatchCard(matchId: string) {
  return useQuery({
    queryKey: ['match', matchId],
    enabled: Boolean(matchId),
    queryFn: () => apiRequest<MatchCard>(`/matches/${matchId}`),
  });
}

export function useDecideMatch(matchId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: MatchDecisionInput) =>
      apiRequest<MatchDecisionOut>(`/matches/${matchId}/decision`, { method: 'POST', body }),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['match', matchId] }),
        qc.invalidateQueries({ queryKey: ['approvals'] }),
        qc.invalidateQueries({ queryKey: ['cases'] }),
        qc.invalidateQueries({ queryKey: ['reunifications'] }),
      ]);
    },
  });
}

export function useCaseVerifications(caseId: string) {
  return useQuery({
    queryKey: ['case', caseId, 'verifications'],
    enabled: Boolean(caseId),
    queryFn: () => apiRequest<VerificationTimelineItem[]>(`/cases/${caseId}/verifications`),
  });
}

export function useReunifications(params?: {
  camp_id?: string;
  status?: ReunificationStatus;
  enabled?: boolean;
}) {
  const qs = new URLSearchParams();
  if (params?.camp_id) qs.set('camp_id', params.camp_id);
  if (params?.status) qs.set('status', params.status);
  const query = qs.toString() ? `?${qs.toString()}` : '';
  return useQuery({
    queryKey: ['reunifications', params?.camp_id ?? '', params?.status ?? ''],
    enabled: params?.enabled ?? true,
    queryFn: () => apiRequest<ReunificationSummary[]>(`/reunifications${query}`),
  });
}

export function useCompleteHandover(reunificationId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (pickup_code: string) =>
      apiRequest<ReunificationActionOut>(`/reunifications/${reunificationId}/complete`, {
        method: 'POST',
        body: { pickup_code },
      }),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['reunifications'] }),
        qc.invalidateQueries({ queryKey: ['found-person'] }),
        qc.invalidateQueries({ queryKey: ['cases'] }),
      ]);
    },
  });
}

export function useCancelReunification(reunificationId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (note: string) =>
      apiRequest<ReunificationActionOut>(`/reunifications/${reunificationId}/cancel`, {
        method: 'POST',
        body: { note },
      }),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['reunifications'] }),
        qc.invalidateQueries({ queryKey: ['found-person'] }),
        qc.invalidateQueries({ queryKey: ['cases'] }),
      ]);
    },
  });
}
