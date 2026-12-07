import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import { useChatSession } from "../../workspace/ChatSession";
import { useWorkspaceState } from "../../workspace/WorkspaceState";
import { Icon } from "../ui/Icon";
import { SidebarChatList, chatDragType, type Project } from "./SidebarChatList";

import { SidebarActionMenu } from "./SidebarActionMenu";
import { PersonaIcon, personaIcon } from "./PersonaIcon";
import { Dialog } from "../ui/Dialog";
import type { ChatPersona, ChatSummary, PersonaFilter } from "../../api/chats";

// the filter value for a group of chats, and what to call it: a persona you can't see any more
// keeps its chats grouped but not its name (the server leaves the name out)
const filterFor = (p: ChatPersona): PersonaFilter => p.persona_id ?? "none";
const labelFor = (p: ChatPersona) => (p.persona_id === null ? "All documents" : p.name ?? "Unavailable persona");

type Editor = { kind: "create"; chatId?: string } | { kind: "rename" | "delete"; project: Project };

export function SidebarProjects({ onNewChat }: { onNewChat: (projectId: string) => void }) {
  const chat = useChatSession()!;
  const api = useAuthenticatedApi();
  const { setDraftSession, setText } = useWorkspaceState();
  const [projects, setProjects] = useState<Project[]>([]);
  const [expanded, setExpanded] = useState<string[]>([]);
  const [target, setTarget] = useState("");
  const [deletingChat, setDeletingChat] = useState<ChatSummary | null>(null);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState<ChatSummary | string | null>(null);
  const [pendingMove, setPendingMove] = useState<{ chatId: string; project: Project } | null>(null);
  // who your chats are with, for the name under each chat and the Recents filter
  const [chatPersonas, setChatPersonas] = useState<ChatPersona[]>([]);
  const [persona, setPersona] = useState<PersonaFilter | undefined>(undefined);
  useEffect(() => {
    let active = true;
    void api<Project[]>("/api/projects").then(rows => {
      if (active) { setProjects(rows); setLoadError(""); setLoaded(true); }
    }).catch(err => { if (active) setLoadError(String(err)); });
    return () => { active = false; };
  }, [api, attempt]);

  // reloaded when a reply finishes (a new chat may have started) and when a chat is deleted or moved
  useEffect(() => {
    if (chat.isStreaming) return;
    let active = true;
    // labels are a nice extra: if they can't load, the list still works without them
    void api<ChatPersona[]>("/api/chats/personas")
      .then(rows => {
        if (!active || !Array.isArray(rows)) return;
        setChatPersonas(rows);
        // a filter for a persona you no longer have chats with is forgotten, so it can't come
        // back on its own when you chat with that persona again
        setPersona(current => current === undefined || rows.some(row => filterFor(row) === current) ? current : undefined);
      })
      .catch(() => {});
    return () => { active = false; };
  }, [api, attempt, chat.isStreaming, revision]);

  const labels = useMemo(() => new Map(chatPersonas.map(p => [p.persona_id, { name: labelFor(p), kind: p.kind }])), [chatPersonas]);
  const selected = persona === undefined ? undefined : chatPersonas.find(p => filterFor(p) === persona);

  async function mutate(operation: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try { await operation(); }
    catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }

  function edit(next: Editor) {
    setName(next.kind === "rename" ? next.project.name : "");
    setError("");
    setEditor(next);
  }

  async function save() {
    if (!editor) return;
    const path = editor.kind === "create" ? "/api/projects" : `/api/projects/${editor.project.id}`;
    if (editor.kind === "delete") {
      await api(path, { method: "DELETE" });
      setProjects(rows => rows.filter(row => row.id !== editor.project.id));
      setExpanded(ids => ids.filter(id => id !== editor.project.id));
      chat.forgetProject(editor.project.id);
      setRevision(editor.project.id);
    } else {
      const saved = await api<Project>(path, {
        method: editor.kind === "create" ? "POST" : "PATCH", body: { name: name.trim() },
      });
      setProjects(rows => [...rows.filter(row => row.id !== saved.id), saved].sort((a, b) => a.name.localeCompare(b.name)));
      if (editor.kind === "create") {
        setExpanded(ids => [...ids, saved.id]);
        setEditor(null);
        if (editor.chatId) {
          setPendingMove({ chatId: editor.chatId, project: saved });
          await fileChat(editor.chatId, saved.id);
          setPendingMove(null);
        }
      }
    }
    setEditor(null);
  }

  async function fileChat(id: string, projectId: string | null) {
    const saved = await api<ChatSummary>(`/api/chats/${encodeURIComponent(id)}/project`, { method: "PUT", body: { project_id: projectId } });
    setRevision(saved);
    if (projectId) setExpanded(ids => ids.includes(projectId) ? ids : [...ids, projectId]);
  }

  function move(id: string, projectId: string | null) {
    void mutate(() => fileChat(id, projectId));
  }

  async function deleteSelected() {
    if (!deletingChat) return;
    await api(`/api/chats/${encodeURIComponent(deletingChat.id)}`, { method: "DELETE" });
    if (chat.clearIfDeleted(deletingChat.id)) {
      setText("");
      setDraftSession(n => n + 1);
    }
    setDeletingChat(null);
    setRevision(deletingChat.id);
  }

  function chats(projectId?: string, only?: PersonaFilter) {
    return <SidebarChatList projects={projects} projectId={projectId} busy={busy} revision={revision}
      labels={labels} persona={only}
      streaming={chat.isStreaming} onMove={move}
      onNewProject={chatId => edit({ kind: "create", chatId })}
      onDelete={item => { setError(""); setDeletingChat(item); }} onOpen={id => {
        setDraftSession(n => n + 1);
        setText("");
        void chat.openChat(id);
      }} />;
  }

  return <div className="sidebar-history">
    <div className="sidebar-heading">Projects
      <button aria-label="Create project" disabled={busy || !loaded} onClick={() => edit({ kind: "create" })}><Icon name="plus" /></button>
    </div>
    {pendingMove && <div role="status"><p>Project “{pendingMove.project.name}” was created. The chat still needs to be moved.</p><button disabled={busy} onClick={() => void mutate(async () => { await fileChat(pendingMove.chatId, pendingMove.project.id); setPendingMove(null); })}>Retry move</button><button disabled={busy} onClick={() => setPendingMove(null)}>Dismiss</button></div>}
    {loadError && <p role="alert">{loadError} <button onClick={() => setAttempt(n => n + 1)}>Retry</button></p>}
    {editor && createPortal(<Dialog centered
      label={editor.kind === "create" ? "New project" : editor.kind === "rename" ? "Rename project" : "Delete project?"}
      closeLabel="Close project dialog"
      onClose={() => { if (!busy) { setError(""); setEditor(null); } }}>
      <form className="new-project-form" onSubmit={event => { event.preventDefault(); void mutate(save); }}>
        <header>
          <span className="new-project-icon"><Icon name={editor.kind === "delete" ? "trash" : "folder"} /></span>
          <h2>{editor.kind === "create" ? "New project" : editor.kind === "rename" ? "Rename project" : "Delete project?"}</h2>
        </header>
        {editor.kind === "delete" ? <p>Delete "{editor.project.name}"? Its chats will stay in Recents.</p> :
          <label>Project name
            <input data-dialog-focus required maxLength={100} placeholder="e.g. Site handover" value={name}
              disabled={busy} onChange={event => setName(event.target.value)} />
          </label>}
        {error && <p role="alert">{error}</p>}
        <div className="confirmation-actions">
          <button type="button" data-dialog-focus={editor.kind === "delete" ? true : undefined}
            disabled={busy} onClick={() => { setError(""); setEditor(null); }}>Cancel</button>
          <button type="submit" className={editor.kind === "delete" ? "confirm-delete" : "create-project-submit"}
            disabled={busy || (editor.kind !== "delete" && !name.trim())}>
            {editor.kind === "delete" ? (busy ? "Deleting..." : "Delete project") :
              editor.kind === "rename" ? (busy ? "Saving..." : "Save") :
                busy ? "Creating..." : editor.kind === "create" && editor.chatId ? "Create and move chat" : "Create project"}
          </button>
        </div>
      </form>
    </Dialog>, document.body)}
    {error && !deletingChat && !editor && <p role="alert">{error}</p>}
    {deletingChat && <Dialog centered label="Delete chat?" closeLabel="Close confirmation"
      onClose={() => { if (!busy) { setError(""); setDeletingChat(null); } }}>
      <h2>Delete chat?</h2>
      <p>“{deletingChat.title}” and its messages will be permanently deleted.</p>
      {error && <p role="alert">{error}</p>}
      <div className="confirmation-actions">
        <button disabled={busy} onClick={() => { setError(""); setDeletingChat(null); }}>Cancel</button>
        <button disabled={busy} className="confirm-delete" onClick={() => void mutate(deleteSelected)}>Delete chat</button>
      </div>
    </Dialog>}
    {loaded && !projects.length && !editor && <div className="sidebar-empty"><Icon name="folder" /><p>No projects yet.</p></div>}
    {projects.map(project => {
      const open = expanded.includes(project.id);
      return <div key={project.id} className="sidebar-project">
        <div className={`project-row ${target === project.id ? "drop-target" : ""}`}
          onDragOver={event => {
            if (busy || !event.dataTransfer.types.includes(chatDragType)) return;
            event.preventDefault();
            event.dataTransfer.dropEffect = "move";
            setTarget(project.id);
          }} onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget as Node)) setTarget(""); }}
          onDrop={event => {
            event.preventDefault();
            setTarget("");
            const id = event.dataTransfer.getData(chatDragType);
            if (id) move(id, project.id);
          }}>
          <button className="recent-chat project-toggle" aria-expanded={open} title={project.name}
            onClick={() => setExpanded(ids => open ? ids.filter(id => id !== project.id) : [...ids, project.id])}>
            <Icon name="folder" /><span>{project.name}</span><span className="project-chevron"><Icon name="chevron" /></span>
          </button>
          <SidebarActionMenu label={`Actions for ${project.name}`} disabled={busy} actions={[
            { label: "New chat in project", icon: "plus", run: () => onNewChat(project.id) },
            { label: "Rename project", icon: "edit", run: () => edit({ kind: "rename", project }) },
            { label: "Delete project", icon: "trash", danger: true, run: () => edit({ kind: "delete", project }) },
          ]} />
        </div>
        {open && chats(project.id)}
      </div>;
    })}
    <div className="sidebar-heading">Recents
      {chatPersonas.length > 1 && <SidebarActionMenu label="Filter chats by persona" icon="filter" active={persona !== undefined}
        disabled={false} actions={[
          { label: "All personas", icon: "chat", selected: persona === undefined, run: () => setPersona(undefined) },
          ...chatPersonas.map(p => ({
            label: labelFor(p), icon: personaIcon(p.persona_id, p.kind) ?? "chat", note: String(p.chats),
            selected: persona === filterFor(p), run: () => setPersona(filterFor(p)),
          })),
        ]} />}
    </div>
    {selected && <button type="button" className="recents-chip" onClick={() => setPersona(undefined)}
      aria-label={`Showing chats with ${labelFor(selected)}. Show all chats`}>
      <PersonaIcon personaId={selected.persona_id} kind={selected.kind} />
      <span>{labelFor(selected)}</span>
      <Icon name="close" />
    </button>}
    {chats(undefined, persona)}
  </div>;
}
