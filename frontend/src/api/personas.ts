import { requestJson } from "./client";

export interface Persona {
  id: number;
  name: string;
  kind: "individual" | "team";
  description: string | null;
  visibility: "private" | "public";
  published: boolean;
  published_at?: string | null;
  updated_at?: string;
  // published but not answering: an access change left someone who sees it unable to open
  // one of its sources. it answers again once that's fixed
  paused?: boolean;
  ready: boolean;
  source_count: number;
  indexed_count: number;
  contributors: { id: number; full_name: string; discipline: string | null; title: string | null }[];
  can_manage: boolean;
  can_review: boolean;
  // may make it available and choose who can consult it
  can_share: boolean;
}

export interface PersonaDetail extends Persona {
  profile: string | null;
}

export interface PersonaRevision {
  number: number;
  status: "draft" | "in_review" | "approved" | "rejected";
  profile: string;
  updated_at: string;
}

// private: only its owner, contributors and admins. named: those and the colleagues picked.
// everyone: every signed-in colleague
export type Availability = "private" | "named" | "everyone";

export interface Colleague {
  user_id: string;
  name: string | null;
  email: string;
}

export interface Sharing {
  availability: Availability;
  published: boolean;
  users: Colleague[];
}

export interface SharingUpdate {
  availability: Availability;
  user_ids?: string[];
}

// body for POST /api/personas (admins only). it starts as a private draft
export interface NewPersona {
  name: string;
  kind: "individual" | "team";
  description: string | null;
  contributor_ids: number[];
  source_ids: number[];
  profile: string;
}

export const listPersonas = (token: string) => requestJson<Persona[]>("/api/personas", { token });
// starter questions for a new chat, written from the persona's own published material; empty
// when it has none to offer (a draft, or the model is unavailable)
export const getSuggestedQuestions = (token: string, personaId: number) =>
  requestJson<{ questions: string[] }>(`/api/personas/${personaId}/suggested-questions`, { token });
