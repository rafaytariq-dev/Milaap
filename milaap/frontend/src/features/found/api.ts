import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiRequest, apiRequestPage, toQueryString } from '../../api/client';
import type {
  Fact,
  FactDeleted,
  FactInput,
  FoundPerson,
  FoundPersonCreate,
  FoundPersonFilters,
  FoundPersonSummary,
  FoundPersonUpdate,
  StatusChange,
} from './types';

export const foundKeys = {
  all: ['found-persons'] as const,
  lists: () => [...foundKeys.all, 'list'] as const,
  list: (filters: FoundPersonFilters) => [...foundKeys.lists(), filters] as const,
  detail: (id: string) => [...foundKeys.all, 'detail', id] as const,
  topics: () => [...foundKeys.all, 'fact-topics'] as const,
};

export function useFoundPersons(filters: FoundPersonFilters) {
  return useQuery({
    queryKey: foundKeys.list(filters),
    queryFn: ({ signal }) =>
      apiRequestPage<FoundPersonSummary>(
        `/found-persons${toQueryString({ ...filters })}`,
        { signal },
      ),
    placeholderData: keepPreviousData,
  });
}

export function useFoundPerson(id: string) {
  return useQuery({
    queryKey: foundKeys.detail(id),
    queryFn: ({ signal }) => apiRequest<FoundPerson>(`/found-persons/${id}`, { signal }),
  });
}

export function useFactTopics() {
  return useQuery({
    queryKey: foundKeys.topics(),
    queryFn: ({ signal }) => apiRequest<string[]>('/found-persons/fact-topics', { signal }),
    staleTime: Infinity,
  });
}

export function useRegisterFoundPerson() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: FoundPersonCreate) =>
      apiRequest<FoundPerson>('/found-persons', { method: 'POST', body }),
    onSuccess: (person) => {
      queryClient.setQueryData(foundKeys.detail(person.id), person);
      void queryClient.invalidateQueries({ queryKey: foundKeys.lists() });
    },
  });
}

/** After a change to one person: store the fresh record and refresh every list. */
function useStorePerson() {
  const queryClient = useQueryClient();
  return (person: FoundPerson) => {
    queryClient.setQueryData(foundKeys.detail(person.id), person);
    void queryClient.invalidateQueries({ queryKey: foundKeys.lists() });
  };
}

export function useUpdateFoundPerson(id: string) {
  const store = useStorePerson();
  return useMutation({
    mutationFn: (body: FoundPersonUpdate) =>
      apiRequest<FoundPerson>(`/found-persons/${id}`, { method: 'PATCH', body }),
    onSuccess: store,
  });
}

export function useChangeStatus(id: string) {
  const store = useStorePerson();
  return useMutation({
    mutationFn: (body: StatusChange) =>
      apiRequest<FoundPerson>(`/found-persons/${id}/status`, { method: 'POST', body }),
    onSuccess: store,
  });
}

export function useAddFact(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: FactInput) =>
      apiRequest<Fact>(`/found-persons/${id}/facts`, { method: 'POST', body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: foundKeys.detail(id) }),
  });
}

export function useDeleteFact(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (factId: string) =>
      apiRequest<FactDeleted>(`/found-persons/${id}/facts/${factId}`, { method: 'DELETE' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: foundKeys.detail(id) }),
  });
}
