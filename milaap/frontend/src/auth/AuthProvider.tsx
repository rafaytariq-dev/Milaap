import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { ApiError, apiRequest } from '../api/client';
import { AuthContext, meQueryKey, type AuthContextValue } from './auth-context';
import { clearToken, getToken, onSessionExpired, setToken } from './token-store';
import type { CurrentUser, LoginResult } from './types';

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setTokenState] = useState<string | null>(() => getToken());
  const [sessionExpired, setSessionExpired] = useState(false);

  const me = useQuery({
    queryKey: meQueryKey,
    queryFn: ({ signal }) => apiRequest<CurrentUser>('/auth/me', { signal }),
    enabled: token !== null,
    retry: false,
    staleTime: Infinity,
  });

  useEffect(
    () =>
      onSessionExpired(() => {
        setTokenState(null);
        setSessionExpired(true);
        queryClient.clear();
      }),
    [queryClient],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await apiRequest<LoginResult>('/auth/login', {
        method: 'POST',
        body: { email, password },
      });
      setToken(result.access_token);
      queryClient.setQueryData(meQueryKey, result.user);
      setSessionExpired(false);
      setTokenState(result.access_token);
      return result.user;
    },
    [queryClient],
  );

  const logout = useCallback(() => {
    clearToken();
    setTokenState(null);
    setSessionExpired(false);
    queryClient.clear();
  }, [queryClient]);

  const { refetch } = me;
  const retry = useCallback(() => {
    void refetch();
  }, [refetch]);

  const value = useMemo<AuthContextValue>(() => {
    const signedIn = token !== null;
    const loadError =
      signedIn && me.error instanceof ApiError && me.error.status !== 401 ? me.error : null;
    return {
      user: signedIn ? (me.data ?? null) : null,
      isLoading: signedIn && me.isPending && me.fetchStatus !== 'idle',
      loadError,
      sessionExpired,
      login,
      logout,
      retry,
    };
  }, [
    token,
    me.data,
    me.error,
    me.isPending,
    me.fetchStatus,
    sessionExpired,
    login,
    logout,
    retry,
  ]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
