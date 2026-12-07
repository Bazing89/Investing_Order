import { afterEach, expect, it, vi } from "vitest";
import { requestJson } from "../api/client";
import { uploadDocuments } from "../api/documents";
import type { DocumentRecord } from "../types";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("aborts a stalled request and reports a timeout", async () => {
  vi.useFakeTimers();
  let signal: AbortSignal | undefined;
  vi.stubGlobal("fetch", vi.fn((_url: string, init: RequestInit) => {
    signal = init.signal as AbortSignal;
    return new Promise<Response>((_resolve, reject) => {
      signal!.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
    });
  }));

  const request = requestJson("/api/auth/login", { body: {} });
  const rejection = expect(request).rejects.toThrow("The server took too long to respond");
  await vi.advanceTimersByTimeAsync(15_000);
  await rejection;
  expect(signal?.aborted).toBe(true);
  expect(vi.getTimerCount()).toBe(0);
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response('{"ok":true}')));
  await expect(requestJson("/api/health")).resolves.toEqual({ ok: true });
  expect(vi.getTimerCount()).toBe(0);
});

it("uploads a document batch using the backend multipart contract and array response", async () => {
  const records: DocumentRecord[] = [{
    id: 7, filename: "notes.md", title: "notes", project_no: null,
    confidentiality: "private", status: "uploaded", uploaded_at: "2026-10-31T12:00:00Z",
    indexed_at: null, uploaded_by: "user-id", error: null, doc_type: null, doc_date: null,
    employee: { id: 2, full_name: "Alex", discipline: null, title: null },
  }];
  const fetchMock = vi.fn<(url: string, init: RequestInit & { body: FormData }) => Promise<Response>>()
    .mockImplementation(async () => Response.json(records));
  vi.stubGlobal("fetch", fetchMock);
  const files = [new File(["notes"], "notes.md"), new File(["handover"], "handover.txt")];

  await expect(uploadDocuments("token", files, 2)).resolves.toEqual(records);
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/documents$/);
  expect(init.method).toBe("POST");
  expect(init.headers).toEqual({ Authorization: "Bearer token" });
  expect(init.body.getAll("files")).toEqual(files);
  expect([...init.body.keys()]).toEqual(["files", "files", "employee_id"]);
  expect(init.body.get("employee_id")).toBe("2");

  await uploadDocuments("token", files);
  expect(fetchMock.mock.calls[1][1].body.has("employee_id")).toBe(false);
});
