import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { listChats, type ChatPersona, type ChatSummary, type PersonaFilter } from "../../api/chats";
import { useAuthenticatedOperation } from "../../auth/useAuthenticatedApi";

import { SidebarActionMenu } from "./SidebarActionMenu";
import { PersonaIcon } from "./PersonaIcon";

export interface Project { id: string; name: string }
// who a chat is with: the name under its title, and whether it's one person or a team (for the icon)
export interface ChatLabel { name: string; kind: ChatPersona["kind"] }
export const chatDragType = "application/x-langan-chat";

interface Props {
  projects: Project[];
  projectId?: string;
  revision: ChatSummary | string | null;
  streaming: boolean;
  busy: boolean;
  onOpen: (id: string) => void;
  onNewProject: (id: string) => void;
  onDelete: (item: ChatSummary) => void;
  onMove: (id: string, project: string | null) => void;
  // only the chats with this persona (Recents' filter)
  persona?: PersonaFilter;
  // who each chat is with, by persona id (null = all documents)
  labels?: Map<number | null, ChatLabel>;
}

const matches = (item: ChatSummary, persona?: PersonaFilter) =>
  persona === undefined || (persona === "none" ? item.persona_id === null : item.persona_id === persona);

export function SidebarChatList({ projects, projectId, revision, streaming, busy, onOpen, onMove, onNewProject, onDelete, persona, labels }: Props) {
  const run = useAuthenticatedOperation();
  const [items, setItems] = useState<ChatSummary[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const generation = useRef(0);
  const lastRevision = useRef(revision);
  const pageCount = useRef(1);
  const retryPage = useRef(false);
  const lastPersona = useRef(persona);
  // a chat filed in a project is listed twice (its folder and Recents), so ids are per list
  const listId = useId();
  useEffect(() => {
    const refresh = () => setAttempt(n => n + 1);
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  useEffect(() => {
    // while a reply streams the list waits (it changes when the reply lands), but a new filter
    // reloads at once: otherwise "Load more" would page through the old list with the new filter
    if (streaming && lastPersona.current === persona) return;
    if (lastPersona.current !== persona) {
      // a different filter starts again from its first page
      lastPersona.current = persona;
      pageCount.current = 1;
    }
    const version = ++generation.current;
    setLoading(true);
    setError("");
    retryPage.current = false;
    void run(async token => {
      let next: string | null = null;
      const rows: ChatSummary[] = [];
      for (let page = 0; page < pageCount.current; page++) {
        const result = await listChats(token, next, 30, projectId, undefined, persona);
        if (generation.current !== version) return { items: [], next_cursor: null };
        rows.push(...result.items);
        next = result.next_cursor;
        if (!next) break;
      }
      return { items: rows, next_cursor: next };
    }).then(page => {
      if (generation.current !== version) return;
      setItems(page.items);
      setCursor(page.next_cursor);
    }).catch(err => {
      if (generation.current === version) setError(String(err));
    }).finally(() => {
      if (generation.current === version) setLoading(false);
    });
    return () => { generation.current++; };
  }, [run, projectId, persona, streaming, attempt]);

  useLayoutEffect(() => {
    if (!revision || lastRevision.current === revision) return;
    lastRevision.current = revision;
    generation.current++;
    setLoading(false);
    setItems(previous => {
      if (typeof revision === "string") return previous.filter(item => item.id !== revision).map(item => item.project_id === revision ? { ...item, project_id: null } : item);
      if ((projectId && revision.project_id !== projectId) || !matches(revision, persona)) return previous.filter(item => item.id !== revision.id);
      const rows = previous.filter(item => item.id !== revision.id);
      return [...rows, revision].sort((a, b) => b.updated_at.localeCompare(a.updated_at) || b.id.localeCompare(a.id));
    });
  }, [revision, projectId, persona]);

  async function more() {
    if (loading || !cursor) return;
    const version = generation.current;
    retryPage.current = true;
    setLoading(true);
    setError("");
    try {
      const page = await run(token => listChats(token, cursor, 30, projectId, undefined, persona));
      if (version !== generation.current) return;
      setItems(previous => [...previous, ...page.items.filter(item => !previous.some(p => p.id === item.id))]);
      setCursor(page.next_cursor);
      pageCount.current++;
    } catch (err) {
      if (version === generation.current) setError(String(err));
    } finally {
      if (version === generation.current) setLoading(false);
    }
  }

  return <div className="saved-chats">
    {items.map(item => {
      const label = labels?.get(item.persona_id);
      const labelId = `${listId}-persona-${item.id}`;
      return <div key={item.id} className="sidebar-chat-row" data-moved={typeof revision === "object" && revision?.id === item.id && (projectId ?? null) === item.project_id || undefined}>
      {/* named by its title; the persona under it is its description, so screen readers hear both */}
      <button className={`recent-chat${label ? " recent-chat--labelled" : ""}`} title={label ? `${item.title} · ${label.name}` : item.title}
        aria-label={item.title} aria-describedby={label ? labelId : undefined} draggable={!busy}
        onDragStart={event => {
          event.dataTransfer.effectAllowed = "move";
          event.dataTransfer.setData(chatDragType, item.id);
        }} onClick={() => onOpen(item.id)}>
        {label ? <span className="recent-chat__text">
          <span className="recent-chat__title">{item.title}</span>
          <span className="recent-chat__persona">
            <PersonaIcon personaId={item.persona_id} kind={label.kind} />
            <span id={labelId}>{label.name}</span>
          </span>
        </span> : <span>{item.title}</span>}
      </button>
      <SidebarActionMenu label={`Actions for ${item.title}`} disabled={busy} actions={[
        { label: "Move to project", icon: "fileMove", children: [
          { label: "New project", icon: "plus", run: () => onNewProject(item.id) },
          ...projects.map(p => ({ label: p.name, icon: "folder" as const, disabled: p.id === item.project_id, run: () => onMove(item.id, p.id) })),
        ] },
        ...(item.project_id ? [{ label: "Remove from project", icon: "unfile" as const, run: () => onMove(item.id, null) }] : []),
        { label: "Delete", icon: "trash", danger: true, run: () => onDelete(item) },
      ]} />
    </div>;
    })}
    {error && <p role="alert">{error} <button onClick={() => { if (retryPage.current && cursor) void more(); else setAttempt(n => n + 1); }}>Retry</button></p>}
    {!error && !loading && !items.length && <p className="recents-empty">
      {projectId ? "No chats in this project." : persona !== undefined ? "No chats with this persona yet." : "Your conversations will live here."}
    </p>}
    {cursor && <button className="sidebar-more" disabled={loading} onClick={more}>Load more chats</button>}
  </div>;
}
