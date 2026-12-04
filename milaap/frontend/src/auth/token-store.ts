/**
 * Holds the access token in memory, mirrored to `sessionStorage` so a reload keeps the user
 * signed in but closing the tab signs them out. Also carries the "session expired" signal from
 * the API client to the auth provider without either importing the other.
 */

const STORAGE_KEY = 'milaap.access_token';

let memoryToken: string | null | undefined;

function storage(): Storage | null {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  if (memoryToken === undefined) {
    memoryToken = storage()?.getItem(STORAGE_KEY) ?? null;
  }
  return memoryToken;
}

export function setToken(token: string): void {
  memoryToken = token;
  try {
    storage()?.setItem(STORAGE_KEY, token);
  } catch {
    // Storage full or disabled: the token still lives in memory for this page.
  }
}

export function clearToken(): void {
  memoryToken = null;
  try {
    storage()?.removeItem(STORAGE_KEY);
  } catch {
    // Nothing stored to remove.
  }
}

type Listener = () => void;
const sessionExpiredListeners = new Set<Listener>();

/** Subscribe to "the server rejected our token". Returns the unsubscribe function. */
export function onSessionExpired(listener: Listener): () => void {
  sessionExpiredListeners.add(listener);
  return () => {
    sessionExpiredListeners.delete(listener);
  };
}

export function notifySessionExpired(): void {
  for (const listener of [...sessionExpiredListeners]) listener();
}
