import { createContext, useContext } from 'react';
import type { ApiError } from '../api/client';
import type { CurrentUser } from './types';

export interface AuthContextValue {
  /** The signed-in user, or null. */
  user: CurrentUser | null;
  /** True while a stored token is being checked against `/auth/me`. */
  isLoading: boolean;
  /** Set when `/auth/me` failed for a reason other than an invalid token (e.g. offline). */
  loadError: ApiError | null;
  /** True after the server rejected the token mid-session, until the next login. */
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<CurrentUser>;
  logout: () => void;
  retry: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export const meQueryKey = ['auth', 'me'] as const;

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>.');
  return value;
}
