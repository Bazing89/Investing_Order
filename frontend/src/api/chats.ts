import type { ChatSource } from "../types";
import { API_URL, ApiError, readErrorMessage, requestJson } from "./client";

/** Saved chats from /api/chats (see backend/app/services/ChatStorage). */
export interface ChatSummary {
  id: string;
  project_id: string | null;
  title: string;
  model: string | null;
  // The persona the chat started with, fixed for the whole chat (null = all documents).
  persona_id: number | null;
  message_count: number;
  // Total time spent in this chat.
  usage_ms: number;
  created_at: string;
  updated_at: string;
}

export interface ChatList { items: ChatSummary[]; next_cursor: string | null }

export interface SavedMessage {
  role: "user" | "assistant";
  content: string;
  status: "complete" | "no_answer" | "error" | "cancelled";
  message_id: string | null;
  model: string | null;
  document_ids: number[];
  // Sources the user can no longer read are already removed by the backend.
  sources: Partial<ChatSource>[];
  duration_ms: number | null;
  usage_ms: number | null;
  created_at: string;
}

export interface ChatDetail extends ChatSummary { messages: SavedMessage[] }

// only the chats with one persona (its id), or "none" for the chats with all documents
export type PersonaFilter = number | "none";

export function listChats(token: string, before?: string | null, limit = 30, projectId?: string, q?: string, persona?: PersonaFilter): Promise<ChatList> {
  const query = new URLSearchParams({ limit: String(limit), ...(before ? { before } : {}) });
  if (projectId) query.set("project_id", projectId);
  if (q?.trim()) query.set("q", q.trim());
  if (persona !== undefined) query.set("persona", String(persona));
  return requestJson<ChatList>(`/api/chats?${query}`, { token });
}

// who your saved chats are with (null = all documents), most recently used first. kind (one
// person or a team) is null for all documents and for a persona you can't see any more
export interface ChatPersona {
  persona_id: number | null;
  name: string | null;
  kind: "individual" | "team" | null;
  chats: number;
}

export function getChat(token: string, id: string): Promise<ChatDetail> {
  return requestJson<ChatDetail>(`/api/chats/${encodeURIComponent(id)}`, { token });
}

export function renameChat(token: string, id: string, title: string): Promise<ChatSummary> {
  return requestJson<ChatSummary>(`/api/chats/${encodeURIComponent(id)}`, { token, method: "PATCH", body: { title } });
}

// 204 has no body, so this can't go through requestJson.
export async function deleteChat(token: string, id?: string): Promise<void> {
  const path = id ? `/api/chats/${encodeURIComponent(id)}` : "/api/chats";
  let resp: Response;
  try {
    resp = await fetch(API_URL + path, { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
  } catch {
    throw new ApiError("Cannot reach the server. Check that the backend is running and try again.", 0);
  }
  if (!resp.ok) throw new ApiError(await readErrorMessage(resp), resp.status);
}
