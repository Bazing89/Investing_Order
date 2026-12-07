import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "../auth/AuthContext";
import { useAuthenticatedApi, useAuthenticatedOperation } from "../auth/useAuthenticatedApi";
import { listDocuments } from "../api/documents";
import { streamChat } from "../api/client";

afterEach(() => vi.unstubAllGlobals());

it("requires login before making a future user-data request", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const { result } = renderHook(useAuthenticatedApi, { wrapper: AuthProvider });
  await expect(result.current("/api/future-data")).rejects.toMatchObject({ status: 401 });
  expect(fetchMock).not.toHaveBeenCalled();
});

it("authenticates document and chat requests, keeps 403 sessions, and expires rejected tokens", async () => {
  let responseStatus = 200;
  const fetchMock = vi.fn(async (url: string) => {
    if (url.endsWith("/login")) return Response.json({ access_token: "active-token" });
    if (url.endsWith("/me")) return Response.json({ user_id: "one", email: "one@example.com" });
    return Response.json({ detail: "Denied" }, { status: responseStatus });
  });
  vi.stubGlobal("fetch", fetchMock);
  const { result } = renderHook(() => ({ auth: useAuth(), run: useAuthenticatedOperation() }),
    { wrapper: AuthProvider });
  await act(() => result.current.auth.login("one@example.com", "password123"));
  await result.current.run(listDocuments);
  expect(fetchMock).toHaveBeenLastCalledWith(expect.stringContaining("/api/documents"),
    expect.objectContaining({ headers: { Authorization: "Bearer active-token" } }));
  responseStatus = 403;
  await expect(result.current.run(listDocuments)).rejects.toMatchObject({ status: 403 });
  expect(result.current.auth.user?.user_id).toBe("one");
  responseStatus = 401;
  sessionStorage.setItem("langan.interviewDraft.one", "unsent answer");
  await act(async () => {
    await expect(result.current.run(token => streamChat(token, [{ role: "user", content: "Hello" }], vi.fn())))
      .rejects.toMatchObject({ status: 401 });
  });
  expect(result.current.auth.user).toBeNull();
  expect(result.current.auth.sessionExpired).toBe(true);
  expect(sessionStorage.getItem("langan.accessToken")).toBeNull();
  expect(sessionStorage.getItem("langan.interviewDraft.one")).toBeNull();
});
