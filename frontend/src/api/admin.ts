import type { DocumentRecord } from "../types";
import type { Role } from "../auth/roles";
import type { Colleague } from "./personas";

export interface AdminUser {
  user_id: string;
  email: string;
  name: string | null;
  role: Role;
  date_created: string;
  left_at: string | null; // when they left the company, null while their account is open
}

export interface Page<T> { items: T[]; total: number }

// both null for a grant made before the admin page existed: nobody knows who gave it or when
export interface Granted { granted_at: string | null; granted_by: string | null }

export interface UserAccess {
  user: AdminUser;
  documents: (Granted & { id: number; title: string; filename: string })[];
  personas: (Granted & { id: number; name: string })[];
}

export interface AdminDocument extends DocumentRecord {
  uploader: Colleague | null;
  grant_count: number;
}

export interface DocumentAccess {
  document_id: number;
  confidentiality: string;
  users: (Colleague & Granted)[];
}

export interface AdminPersona {
  id: number;
  name: string;
  kind: "individual" | "team";
  published: boolean;
  paused: boolean;
  availability: "private" | "named" | "everyone";
  grant_count: number;
  owner: Colleague | null;
  contributors: string[];
}

// what stops a persona's version (the live one, otherwise the newest) from working for the
// people who'd see it. everyone: shared with everyone, so its sources have to be public
export interface PersonaBlockers {
  persona_id: number;
  revision: number | null;
  everyone: boolean;
  documents: { id: number; title: string; confidentiality: string; missing: Colleague[] }[];
}

// the 409 an admin gets for sharing a persona with someone who can't open its sources
export function blockersIn(detail: unknown): PersonaBlockers | null {
  const blockers = (detail as { blockers?: PersonaBlockers } | null)?.blockers;
  return blockers && Array.isArray(blockers.documents) ? blockers : null;
}

export interface LogEntry {
  id: number;
  created_at: string;
  actor: string;
  action: string;
  summary: string;
  target_user_id: string | null;
  document_id: number | null;
  persona_id: number | null;
  details: Record<string, unknown>;
}

export interface LogPage { items: LogEntry[]; next_before: number | null }

export const isPublic = (confidentiality: string) => confidentiality === "public";
