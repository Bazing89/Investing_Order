import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { fetchCurrentUser, loginUser, type User } from "../api/auth";
import { ApiError } from "../api/client";

interface AuthState {
  user: User | null;
  token: string | null;
  // Set when a session ended because the token expired or was rejected.
  sessionExpired: boolean;
  isRestoring: boolean;
  restoreError: boolean;
  retryRestore: () => void;
  expireSession: (token: string) => void;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  // Re-checks the token with the backend; clears auth if it is no longer valid.
  verifySession: () => Promise<void>;
  // Reloads the signed-in user from the backend, after something changed it (say their role).
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

const SESSION_KEY = "langan.accessToken";
function storedToken(): string | null {
  try { return sessionStorage.getItem(SESSION_KEY); } catch { return null; }
}
function storeToken(token: string | null) {
  try {
    if (token) sessionStorage.setItem(SESSION_KEY, token);
    else {
      sessionStorage.removeItem(SESSION_KEY);
      Object.keys(sessionStorage).filter(key => key.startsWith("langan.interviewDraft.")).forEach(key => sessionStorage.removeItem(key));
    }
  } catch { /* Authentication still works when browser storage is unavailable. */ }
}

// Reads the `exp` claim (seconds) for a UI-only expiry timer; the backend still validates the token.
function tokenExpiryMs(token: string): number | null {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<{ user: User; token: string } | null>(null);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [initialToken] = useState(storedToken);
  const [isRestoring, setIsRestoring] = useState(Boolean(initialToken));
  const [restoreError, setRestoreError] = useState(false);
  const [restoreAttempt, setRestoreAttempt] = useState(0);
  const retryRestore = useCallback(() => setRestoreAttempt(value => value + 1), []);
  const activeToken = useRef<string | null>(initialToken);
  const generation = useRef(0);

  const logout = useCallback(() => {
    generation.current++;
    activeToken.current = null;
    storeToken(null);
    setIsRestoring(false);
    setRestoreError(false);
    setSession(null);
    setSessionExpired(false);
  }, []);

  const expire = useCallback(() => {
    generation.current++;
    activeToken.current = null;
    storeToken(null);
    setIsRestoring(false);
    setRestoreError(false);
    setSession(null);
    setSessionExpired(true);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const attempt = ++generation.current;
    const { access_token } = await loginUser({ email, password });
    const user = await fetchCurrentUser(access_token);
    if (generation.current !== attempt) return;
    activeToken.current = access_token;
    storeToken(access_token);
    setSession({ user, token: access_token });
    setSessionExpired(false);
  }, []);

  const token = session?.token ?? null;

  // Never trust cached profile data: restore identity through the backend.
  useEffect(() => {
    if (!initialToken || activeToken.current !== initialToken) return;
    setIsRestoring(true);
    setRestoreError(false);
    let cancelled = false;
    const attempt = generation.current;
    void fetchCurrentUser(initialToken).then((user) => {
      if (!cancelled && generation.current === attempt) {
        setSession({ user, token: initialToken });
      }
    }).catch((err: unknown) => {
      if (!cancelled && generation.current === attempt) {
        if (err instanceof ApiError && err.status === 401) expire();
        else setRestoreError(true);
      }
    }).finally(() => {
      if (!cancelled && generation.current === attempt) setIsRestoring(false);
    });
    return () => { cancelled = true; };
  }, [initialToken, expire, restoreAttempt]);

  useEffect(() => {
    if (!restoreError) return;
    window.addEventListener("online", retryRestore);
    return () => window.removeEventListener("online", retryRestore);
  }, [restoreError, retryRestore]);

  // An old request must not expire a newer account's session.
  const expireSession = useCallback((rejectedToken: string) => {
    if (activeToken.current === rejectedToken) expire();
  }, [expire]);

  const verifySession = useCallback(async () => {
    if (!token) return;
    try {
      await fetchCurrentUser(token);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) expireSession(token);
    }
  }, [token, expireSession]);

  const refreshUser = useCallback(async () => {
    if (!token) return;
    const attempt = generation.current;
    try {
      const user = await fetchCurrentUser(token);
      // a logout or another login meanwhile wins
      if (generation.current === attempt && activeToken.current === token) setSession({ user, token });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) expireSession(token);
    }
  }, [token, expireSession]);

  useEffect(() => {
    if (!token) return;
    const expiresAt = tokenExpiryMs(token);
    if (expiresAt === null) return;
    const timer = setTimeout(expire, Math.max(expiresAt - Date.now(), 0));
    return () => clearTimeout(timer);
  }, [token, expire]);

  const value = useMemo<AuthState>(
    () => ({ user: session?.user ?? null, token, sessionExpired, isRestoring, restoreError, retryRestore, expireSession, login, logout, verifySession, refreshUser }),
    [session, token, sessionExpired, isRestoring, restoreError, retryRestore, expireSession, login, logout, verifySession, refreshUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider.");
  return ctx;
}
