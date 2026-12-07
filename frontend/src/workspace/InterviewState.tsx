import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useAuthenticatedApi } from "../auth/useAuthenticatedApi";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../api/client";

export interface InterviewSummary {
  interview_id: string;
  user_id: string;
  subject?: string | null;
  role?: string | null;
  created_at?: string;
  status: "in_progress" | "completed";
  confirmed_at: string | null;
}

export function interviewTitle({ subject, role }: Pick<InterviewSummary, "subject" | "role">) {
  const title = subject?.trim();
  if (title && !/^(project knowledge interview|interview)$/i.test(title)) return title;
  return role?.trim() ? `${role.trim()} interview` : "Knowledge interview";
}

export interface InterviewRecord extends InterviewSummary {
  answer_mode: "unstarted" | "manual" | "agent";
  next_question: string | null;
  current_topic: number;
  employee_id: number | null;
  updated_at: string;
  server_time?: string;
  answer_interval_limit_ms?: number;
  summary: { topic: string; captured: string[]; gaps: string[] }[] | null;
  document_id: number | null;
  clock_ms: number;
  topics: string[];
  // the persona the confirmed transcript is built into
  persona_target: "individual" | "role";
  persona_id: number | null;
  persona_status: "building" | "drafted" | "deferred" | "failed" | null;
  persona_error: string | null;
  turns: { id: number; question: string; answer: string }[];
}

function useInterviewState(interviewId?: string) {
  const api = useAuthenticatedApi();
  const { user } = useAuth();
  const [record, setRecord] = useState<InterviewRecord | null>();
  const [items, setItems] = useState<InterviewSummary[]>();
  const [error, setError] = useState("");
  const [listError, setListError] = useState("");
  const [busy, setBusy] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const canEdit = !!user && !!record && record.user_id === user.user_id && !unavailable;
  const mounted = useRef(false);
  const generation = useRef(0);
  const writing = useRef(false);

  const reload = useCallback(async () => {
    if (writing.current) return;
    const current = ++generation.current;
    const active = () => mounted.current && current === generation.current;
    async function history() {
      const all: InterviewSummary[] = [];
      for (let offset = 0; active(); offset += 100) {
        const page = await api<{ items: InterviewSummary[] }>(
          "/api/interviews?limit=100" + (offset ? `&offset=${offset}` : ""),
        );
        all.push(...page.items);
        if (page.items.length < 100) break;
      }
      return [...new Map(all.map(item => [item.interview_id, item])).values()];
    }
    const results = await Promise.all([
      history()
        .then(result => { if (active()) { setItems(result); setListError(""); } })
        .catch(err => { if (active()) setListError(String(err)); }),
      (interviewId ? api<InterviewRecord>(`/api/interviews/${encodeURIComponent(interviewId)}`) : Promise.resolve(null))
        .then(result => { if (active()) { setRecord(result); setError(""); setUnavailable(false); return result; } })
        .catch(err => {
          if (!active()) return;
          if (err instanceof ApiError && err.status === 404) {
            setRecord(null);
            setUnavailable(true);
          }
          setError(String(err));
        }),
    ]);
    return results[1];
  }, [api, interviewId]);

  useEffect(() => {
    mounted.current = true;
    void reload();
    const refresh = () => { if (!document.hidden) void reload(); };
    window.addEventListener("focus", refresh);
    const timer = window.setInterval(refresh, 15000);
    return () => {
      mounted.current = false;
      generation.current++;
      window.removeEventListener("focus", refresh);
      window.clearInterval(timer);
    };
  }, [reload]);

  // Writes invalidate older reads. A response from an interview left behind cannot
  // replace the newly selected interview; the provider is keyed by its route ID.
  const save = async (path: string, options: { method: string; body?: unknown; timeoutMs?: number }) => {
    if (unavailable || (interviewId && !canEdit)) throw new Error("This interview is read-only.");
    if (writing.current) throw new Error("Wait for the current interview change to finish.");
    writing.current = true;
    generation.current++;
    setBusy(true);
    try {
      const saved = await api<InterviewRecord>(path, options);
      if (mounted.current) {
        setError("");
        if (options.method === "DELETE") {
          setRecord(null);
          setItems(previous => previous?.filter(item => item.interview_id !== interviewId));
        } else {
          setRecord(saved);
          setItems(previous => [saved, ...(previous ?? []).filter(item => item.interview_id !== saved.interview_id)]);
        }
      }
      return saved;
    } finally {
      writing.current = false;
      if (mounted.current) setBusy(false);
    }
  };
  return { record, items, error, listError, busy, unavailable, canEdit, reload, save };
}

const InterviewContext = createContext<ReturnType<typeof useInterviewState> | null>(null);

export function InterviewStateProvider({ interviewId, children }: { interviewId?: string; children: ReactNode }) {
  const value = useInterviewState(interviewId);
  return <InterviewContext.Provider value={value}>{children}</InterviewContext.Provider>;
}

export function useInterview() {
  const value = useContext(InterviewContext);
  if (!value) throw new Error("Interview state requires InterviewStateProvider.");
  return value;
}
