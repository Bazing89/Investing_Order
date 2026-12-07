import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { listDocuments, uploadDocuments, deleteDocument } from "../api/documents";
import { useDocuments } from "../hooks/useDocuments";
import type { DocumentRecord } from "../types";

vi.mock("../api/documents", () => ({ listDocuments: vi.fn(), uploadDocuments: vi.fn(), deleteDocument: vi.fn() }));
const { run } = vi.hoisted(() => ({ run: <T,>(operation: (token: string) => Promise<T>) => operation("test-token") }));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedOperation: () => run }));

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
const doc = (id: number): DocumentRecord => ({
  id, filename: `notes-${id}.txt`, title: "Notes", project_no: null,
  confidentiality: "private", status: "uploaded", uploaded_at: "2026-10-31T12:00:00Z",
  indexed_at: null, uploaded_by: "user", error: null, doc_type: null, doc_date: null,
  employee: { id: 1, full_name: "Alex", discipline: null, title: null },
});
beforeEach(() => vi.resetAllMocks());

it("ignores a pre-upload refresh and reconciles against the post-upload list", async () => {
  const stale = deferred<DocumentRecord[]>();
  const current = deferred<DocumentRecord[]>();
  vi.mocked(listDocuments).mockReturnValueOnce(stale.promise).mockReturnValueOnce(current.promise);
  vi.mocked(uploadDocuments).mockResolvedValue([doc(2)]);
  const { result } = renderHook(useDocuments);
  let upload!: Promise<boolean>;
  await act(async () => { upload = result.current.upload([new File(["notes"], "notes.txt")]); });
  expect(result.current.documents.map(row => row.id)).toEqual([2]);
  await act(async () => { stale.resolve([doc(1)]); await stale.promise; });
  expect(result.current.documents.map(row => row.id)).toEqual([2]);
  expect(result.current.isLoading).toBe(true);
  await act(async () => { current.resolve([doc(2), doc(1)]); expect(await upload).toBe(true); });
  expect(result.current.documents.map(row => row.id)).toEqual([2, 1]);
  expect(result.current.isLoading).toBe(false);
});

it("does not restore a deleted document from an older refresh", async () => {
  const stale = deferred<DocumentRecord[]>();
  vi.mocked(listDocuments).mockResolvedValueOnce([doc(1), doc(2)]).mockReturnValueOnce(stale.promise).mockResolvedValueOnce([doc(2)]);
  vi.mocked(deleteDocument).mockResolvedValue(undefined);
  const { result } = renderHook(useDocuments);
  await waitFor(() => expect(result.current.isLoading).toBe(false));
  let refresh!: Promise<void>;
  act(() => { refresh = result.current.refresh(); });
  await act(() => result.current.remove(1));
  await act(async () => { stale.resolve([doc(1), doc(2)]); await refresh; });
  expect(result.current.documents.map(row => row.id)).toEqual([2]);
  expect(result.current.error).toBeNull();
});

it("keeps the latest refresh result and ignores an older request's error", async () => {
  const stale = deferred<DocumentRecord[]>();
  vi.mocked(listDocuments).mockReturnValueOnce(stale.promise).mockResolvedValueOnce([doc(3)]);
  const { result } = renderHook(useDocuments);
  await act(() => result.current.refresh());
  await act(async () => { stale.reject(new Error("Old failure")); await stale.promise.catch(() => {}); });
  expect(result.current.documents.map(row => row.id)).toEqual([3]);
  expect(result.current.error).toBeNull();
  expect(result.current.isLoading).toBe(false);
});

it("keeps successful mutation updates when post-mutation reconciliation fails", async () => {
  vi.mocked(listDocuments).mockResolvedValueOnce([doc(1)]).mockRejectedValueOnce(new Error("Refresh failed"));
  vi.mocked(uploadDocuments).mockResolvedValue([doc(2)]);
  const { result } = renderHook(useDocuments);
  await waitFor(() => expect(result.current.isLoading).toBe(false));
  await act(async () => { expect(await result.current.upload([new File(["notes"], "notes.txt")])).toBe(true); });
  expect(result.current.documents.map(row => row.id)).toEqual([2, 1]);
  expect(result.current.error).toBe("Refresh failed");
  expect(result.current.uploadSummary).toContain("Processing starts automatically.");
  expect(result.current.isUploading).toBe(false);
});
