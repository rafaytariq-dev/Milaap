import { describe, expect, it, vi } from 'vitest';
import {
  clearToken,
  getToken,
  notifySessionExpired,
  onSessionExpired,
  setToken,
} from './token-store';

describe('token store', () => {
  it('keeps the token in memory and sessionStorage, and clears both', () => {
    expect(getToken()).toBeNull();
    setToken('abc');
    expect(getToken()).toBe('abc');
    expect(window.sessionStorage.getItem('milaap.access_token')).toBe('abc');

    clearToken();
    expect(getToken()).toBeNull();
    expect(window.sessionStorage.getItem('milaap.access_token')).toBeNull();
  });

  it('notifies and unsubscribes session-expired listeners', () => {
    const listener = vi.fn();
    const unsubscribe = onSessionExpired(listener);
    notifySessionExpired();
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
    notifySessionExpired();
    expect(listener).toHaveBeenCalledTimes(1);
  });
});
