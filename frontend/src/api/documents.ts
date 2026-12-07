import type { DocumentRecord } from "../types";
import { API_URL, ApiError, readErrorMessage } from "./client";

async function request(token: string, path: string, init: RequestInit = {}, timeoutMs = 15_000): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(API_URL + path, {
      ...init, headers: { Authorization: 'Bearer ' + token }, signal: controller.signal,
    });
    if (!response.ok) throw new ApiError(await readErrorMessage(response), response.status);
    return response;
  } catch (error) {
    if (controller.signal.aborted) throw new ApiError("The server took too long to respond. Refresh the document list before retrying.", 0);
    if (error instanceof TypeError) throw new ApiError("Cannot reach the document server. Check that the backend is running and try again.", 0);
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

export async function listDocuments(token: string, ownUploads = false, collection?: string): Promise<DocumentRecord[]> {
  const query = new URLSearchParams();
  if (ownUploads && !collection) query.set("uploaded_by", "me");
  if (collection) query.set("contribution", collection);
  return (await request(token, "/api/documents" + (query.size ? "?" + query : ""))).json();
}

// A batch is atomic: the backend accepts up to 1000 files and returns the new documents.
// Files already on the profile are skipped, so the array can be shorter, or empty.
export async function uploadDocuments(token: string, files: File[], employeeId?: number, importPersonas = false, collection?: string): Promise<DocumentRecord[]> {
  const form = new FormData();
  files.forEach(file => form.append("files", file));
  if (employeeId !== undefined) form.append("employee_id", String(employeeId));
  if (importPersonas) form.append("import_personas", "true");
  if (collection) form.append("contribution", "true");
  if (collection && collection !== "draft") form.append("interview_id", collection);
  return (await request(token, "/api/documents", { method: "POST", body: form }, 300_000)).json();
}

export async function deleteDocument(token: string, id: number): Promise<void> {
  await request(token, '/api/documents/' + id, { method: "DELETE" });
}

// Fetch with the bearer token; a normal link cannot attach Authorization headers.
export async function downloadDocument(token: string, id: number, filename: string): Promise<void> {
  const response = await request(token, '/api/documents/' + id + '/download');
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export async function getDocument(token: string, id: number): Promise<DocumentRecord> {
  return (await request(token, `/api/documents/${id}`)).json();
}
