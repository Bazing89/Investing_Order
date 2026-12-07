import { useCallback } from "react";
import { ApiError, requestJson } from "../api/client";
import { useAuth } from "./AuthContext";

// Future user-data APIs can use this hook without accepting a caller-supplied user ID.
// The backend must derive ownership from the bearer token and enforce access itself.
export function useAuthenticatedApi() {
  const run = useAuthenticatedOperation();
  return useCallback(<T,>(
    path: string,
    options: { method?: string; body?: unknown; timeoutMs?: number } = {},
  ): Promise<T> => run(token => requestJson<T>(path, { ...options, token })), [run]);
}

// Capture the request's token so a late 401 cannot expire a newer session.
export function useAuthenticatedOperation() {
  const { token, expireSession } = useAuth();
  return useCallback(async <T,>(
    operation: (token: string) => Promise<T>,
  ): Promise<T> => {
    if (!token) throw new ApiError("Log in to continue.", 401);
    try {
      return await operation(token);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) expireSession(token);
      throw err;
    }
  }, [token, expireSession]);
}
