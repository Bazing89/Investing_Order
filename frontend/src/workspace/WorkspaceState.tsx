import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Persona } from "../api/personas";
function useWorkspaceValues(userId?: string) {
  const [sidebar, setSidebar] = useState(() => window.innerWidth > 800);
  const [persona, setPersona] = useState<Persona | null>(null);
  const [draftSession, setDraftSession] = useState(0);
  const [text, setText] = useState("");
  const draftKey = userId ? `langan.interviewDraft.${userId}` : null;
  const [interviewDraft, setInterviewDraft] = useState(() => {
    try {
      const saved = JSON.parse(draftKey ? sessionStorage.getItem(draftKey) ?? "null" : "null");
      if (saved && typeof saved.interviewId === "string" && typeof saved.text === "string" && Number.isInteger(saved.turn) && saved.turn >= 0) {
        return { interviewId: saved.interviewId as string, turn: saved.turn as number, text: saved.text as string };
      }
    } catch { /* Keep in-memory drafts when browser storage is unavailable. */ }
    return { interviewId: "", turn: 0, text: "" };
  });
  useEffect(() => {
    if (!draftKey) return;
    try {
      if (interviewDraft.text) sessionStorage.setItem(draftKey, JSON.stringify(interviewDraft));
      else sessionStorage.removeItem(draftKey);
    } catch { /* In-memory editing still works. */ }
  }, [draftKey, interviewDraft]);
  const [libraryQuery, setLibraryQuery] = useState("");
  const [discipline, setDiscipline] = useState("");
  const [pickerQuery, setPickerQuery] = useState("");
  return { draftSession, setDraftSession, sidebar, setSidebar, persona, setPersona, text, setText, interviewDraft, setInterviewDraft,
    libraryQuery, setLibraryQuery, discipline, setDiscipline, pickerQuery, setPickerQuery };
}
const WorkspaceContext = createContext<ReturnType<typeof useWorkspaceValues> | null>(null);
// Mounted inside the user-keyed authentication boundary. Interview drafts survive a
// refresh in this tab; authentication clears stored drafts when the session ends.
export function WorkspaceStateProvider({ children, userId }: {
  children: ReactNode;
  userId?: string;
}) {
  const value = useWorkspaceValues(userId);
  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
export function useWorkspaceState() {
  const value = useContext(WorkspaceContext);
  if (!value)
    throw new Error("Workspace state requires WorkspaceStateProvider.");
  return value;
}
