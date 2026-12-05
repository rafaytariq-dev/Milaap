import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest, apiRequestPage, toQueryString } from '../../api/client';
import type {
  AdminSystem,
  Camp,
  CampInput,
  HealthWithWorker,
  StaffUser,
  UserCreateInput,
  UserFilters,
  UserUpdateInput,
} from './types';

export const campKeys = { all: ['camps'] as const };

export const userKeys = {
  all: ['users'] as const,
  list: (filters: UserFilters) => [...userKeys.all, 'list', filters] as const,
};

/** Every camp (any signed-in user may read them). */
export function useCamps() {
  return useQuery({
    queryKey: campKeys.all,
    queryFn: ({ signal }) => apiRequest<Camp[]>('/camps', { signal }),
    staleTime: 60_000,
  });
}

export function useCreateCamp() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CampInput) => apiRequest<Camp>('/camps', { method: 'POST', body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: campKeys.all }),
  });
}

export function useUpdateCamp() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: Partial<CampInput> }) =>
      apiRequest<Camp>(`/camps/${id}`, { method: 'PATCH', body }),
    onSuccess: async () => {
      // Camp names also appear in found-person and user lists.
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: campKeys.all }),
        queryClient.invalidateQueries({ queryKey: ['found-persons'] }),
        queryClient.invalidateQueries({ queryKey: userKeys.all }),
      ]);
    },
  });
}

export function useUsers(filters: UserFilters) {
  return useQuery({
    queryKey: userKeys.list(filters),
    queryFn: ({ signal }) =>
      apiRequestPage<StaffUser>(`/users${toQueryString({ ...filters })}`, { signal }),
    placeholderData: keepPreviousData,
  });
}

export function useCreateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: UserCreateInput) =>
      apiRequest<StaffUser>('/users', { method: 'POST', body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userKeys.all }),
  });
}

export function useUpdateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: UserUpdateInput }) =>
      apiRequest<StaffUser>(`/users/${id}`, { method: 'PATCH', body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userKeys.all }),
  });
}

export function useResetPassword() {
  return useMutation({
    mutationFn: ({ id, password }: { id: string; password: string }) =>
      apiRequest<StaffUser>(`/users/${id}/reset-password`, {
        method: 'POST',
        body: { password },
      }),
  });
}

export function useAdminSystem() {
  return useQuery({
    queryKey: ['admin', 'system'],
    queryFn: ({ signal }) => apiRequest<AdminSystem>('/admin/system', { signal }),
    refetchInterval: 15_000,
  });
}

export function useHealthCheck(deep = false) {
  return useQuery({
    queryKey: ['health', deep ? 'deep' : 'basic'],
    queryFn: ({ signal }) =>
      apiRequest<HealthWithWorker>(deep ? '/health?deep=true' : '/health', { signal }),
    enabled: !deep,
  });
}

export function useRetryDeadJob() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) =>
      apiRequest<{ status: string; id: string }>(`/admin/jobs/${jobId}/retry`, {
        method: 'POST',
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['admin', 'system'] });
    },
  });
}

export function useRunPurgeNow() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest<Record<string, number>>('/admin/purge', { method: 'POST' }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['admin', 'system'] });
    },
  });
}
