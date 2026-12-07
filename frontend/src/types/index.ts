export type ChatRole = "user" | "assistant";

export interface ChatMessage {
  messageId?: string;
  documentIds?: number[];
  role: ChatRole;
  content: string;
  status?: "complete" | "no_answer" | "error" | "cancelled";
  attachments?: string[];
  // What the answer was built from (the metadata event, or the saved message).
  sources?: ChatSource[];
  // What a persona chat is looking up before its reply starts (the status event).
  searching?: string;
  model?: string;
  usage?: { prompt_tokens: number; completion_tokens: number };
}

export type ChatModel = "gemini-3.1-flash-lite";

export interface ChatSource {
  rank: number;
  score: number;
  document_id: number;
  // every document behind it: more than one for a summary (backend raptor.py)
  document_ids?: number[];
  filename: string;
  section: string;
  // the start of its text, shown when a citation is hovered (older saved chats don't have it)
  excerpt?: string;
}

/** Events streamed by POST /api/chat (see backend/app/api/routes/chat.py). */
export type StreamEvent =
  | { type: "status"; message: string }
  | { type: "metadata"; conversation_id: string; message_id: string; answered: boolean; sources: ChatSource[] }
  | { type: "token"; content: string }
  | { type: "done" }
  | { type: "usage"; prompt_tokens: number; completion_tokens: number }
  | { type: "error"; message: string };

export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";

/** A source document as returned by GET /api/documents. */
export interface DocumentRecord {
  id: number;
  filename: string;
  title: string;
  project_no: string | null;
  confidentiality: string;
  status: DocumentStatus;
  uploaded_at: string;
  indexed_at: string | null;
  uploaded_by: string | null;
  error: string | null;
  doc_type: string | null;
  doc_date: string | null;
  /** "jane.zip/Jane_Doe/report.pdf" for a file that came out of a zip, null for a plain upload. */
  source_path?: string | null;
  employee: { id: number; full_name: string; discipline: string | null; title: string | null };
}

/** A demo persona covering a sector or an individual example. */
export interface Persona {
  id: string;
  name: string;
  knowledgeSource: string;
  scope: "sector" | "individual";
  discipline: string;
  role: string;
  expertise: string[];
  description: string;
}

export interface DemoDocument {
  id: string;
  personaId: string;
  addedOn: string; // YYYY-MM-DD
}

/** Conversations started with one persona on one day. */
export interface DailyUsage {
  date: string; // YYYY-MM-DD
  personaId: string;
  conversations: number;
}
