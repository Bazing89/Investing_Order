import type { ChatMessage, ChatModel, StreamEvent } from "../types";
import { parseSseBuffer } from "./sse";

export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail?: unknown,
  ) {
    super(message);
  }
}

async function readApiError(resp: Response): Promise<ApiError> {
  let detail;
  try {
    detail = (await resp.json()).detail;
  } catch {
    // A non-JSON response still carries an HTTP status.
  }
  let message = `The server returned ${resp.status}.`;
  if (typeof detail === "string") message = detail;
  else if (typeof detail?.message === "string") message = detail.message;
  else if (Array.isArray(detail)) {
    const messages = detail.map(item => typeof item?.msg === "string" ? item.msg.replace(/^Value error, /, "") : "").filter(Boolean);
    if (messages.length) message = messages.join(" ");
  }
  return new ApiError(message, resp.status, detail);
}

export async function readErrorMessage(resp: Response): Promise<string> {
  return (await readApiError(resp)).message;
}

export async function requestJson<T>(
  path: string,
  options: { method?: string; body?: unknown; token?: string | null; timeoutMs?: number } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.token) headers.Authorization = `Bearer ${options.token}`;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? 15_000);
  try {
    let resp: Response;
    try {
      resp = await fetch(`${API_URL}${path}`, {
        method: options.method ?? (options.body !== undefined ? "POST" : "GET"),
        headers,
        body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });
    } catch {
      throw new ApiError("Cannot reach the server. Check that the backend is running and try again.", 0);
    }
    if (!resp.ok) throw await readApiError(resp);
    if (resp.status === 204) return undefined as T;
    return await resp.json();
  } catch (err) {
    if (controller.signal.aborted) {
      throw new ApiError("The server took too long to respond. Please try again.", 0);
    }
    throw err;
  } finally {
    clearTimeout(timeout);
  }
}

export async function streamChat(
  token: string,
  messages: ChatMessage[],
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
  documentIds: number[] = [],
  model?: ChatModel,
  conversationId?: string,
  persona?: number,
  projectId?: string,
  regenerateId?: string,
): Promise<void> {
  const resp = await fetch(`${API_URL}/api/chat`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      messages: messages.map(({ role, content }) => ({ role, content })),
      ...(documentIds.length ? { document_ids: documentIds } : {}),
      regenerate_message_id: regenerateId,
      model, conversation_id: conversationId, project_id: projectId,
      ...(persona !== undefined ? { persona_id: persona } : {}),
    }),
    signal,
  });
  if (!resp.ok) throw await readApiError(resp);
  if (!resp.body) {
    throw new Error(`The server returned ${resp.status}.`);
  }

  const reader = resp.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const parsed = parseSseBuffer(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach(onEvent);
  }
}
