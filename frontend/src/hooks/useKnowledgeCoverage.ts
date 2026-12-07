import { useEffect, useRef, useState } from "react";
import { useAuthenticatedApi } from "../auth/useAuthenticatedApi";
import type { CoverageState } from "../api/knowledgeAssessment";
import type { DocumentRecord } from "../types";

export function useKnowledgeCoverage(documents: DocumentRecord[], interviewId?: string, combined = false, contribution = true) {
  const api = useAuthenticatedApi();
  const body = JSON.stringify(contribution ? { contribution: true, interview_id: interviewId, combined } : {});
  const version = JSON.stringify([body, documents.map(d => [d.id, d.status, d.indexed_at, d.error])]);
  const retryVersion = useRef<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [saved, setSaved] = useState<{ version: string; state: CoverageState | null; error: string }>();
  useEffect(() => {
    const request = JSON.parse(body);
    let active = true;
    let inFlight = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      if (!active || inFlight) return;
      clearTimeout(timer);
      if (document.hidden) { timer = setTimeout(refresh, 3000); return; }
      inFlight = true;
      let delay = 3000;
      try {
        const retrying = retryVersion.current === version;
        retryVersion.current = null;
        const path = retrying ? "/api/knowledge-assessments/retry" : "/api/knowledge-assessments/current";
        const state = await api<CoverageState>(path, { method: "POST", body: request });
        if (!state || !["not_checked", "queued", "running", "current", "failed"].includes(state.state)) {
          throw new Error("Coverage status unavailable");
        }
        if (active) setSaved({ version, state, error: "" });
        if (state.state === "current" || state.state === "not_checked" || state.state === "failed") delay = 30_000;
      } catch {
        if (active) setSaved({ version, state: null, error: "Document review is temporarily unavailable." });
        delay = 10_000;
      } finally {
        inFlight = false;
        if (active) timer = setTimeout(refresh, delay);
      }
    }
    void refresh();
    window.addEventListener("focus", refresh);
    return () => { active = false; clearTimeout(timer); window.removeEventListener("focus", refresh); };
  }, [api, body, version, attempt]);
  const current = saved?.version === version ? saved : undefined;
  const loading = !current;
  const coverage = current?.state ?? null;
  return {
    coverage, coverageError: current?.error ?? "", coverageLoading: loading,
    retry: () => {
      retryVersion.current = version;
      setSaved(undefined);
      setAttempt(previous => previous + 1);
    },
  };
}
