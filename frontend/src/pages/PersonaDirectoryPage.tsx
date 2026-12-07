import { useState } from "react";
import { usePersonas } from "../hooks/usePersonas";
import type { Persona } from "../api/personas";
import { useWorkspaceState } from "../workspace/WorkspaceState";
import { navigate } from "../routing/routes";
import { Icon } from "../components/ui/Icon";
import { PersonaDetailsDialog } from "../components/personas/PersonaDetailsDialog";
import { useChatSession } from "../workspace/ChatSession";
export function PersonaDirectoryPage() {
  const { libraryQuery, setLibraryQuery, discipline, setDiscipline, setPersona, setDraftSession } = useWorkspaceState();
  const chat = useChatSession();
  const { personas, loading, error, reload } = usePersonas();
  const [detailId, setDetailId] = useState<number | null>(null);
  const detail = personas.find(p => p.id === detailId);
  // The open chat keeps its persona, so picking one here starts a new chat with it.
  const choose = (p: Persona) => {
    if (chat?.isLoading || (chat?.personaLocked && chat.chatPersona !== p.id)) { chat.reset(); setDraftSession(value => value + 1); }
    setPersona(p); setDetailId(null); navigate("chat");
  };
  const filtered = personas.filter(p => `${p.name} ${p.description ?? ""} ${p.contributors.map(c => c.full_name).join(" ")}`.toLowerCase().includes(libraryQuery.toLowerCase()) && (!discipline || p.kind === discipline));
  return <>
    <main className="content-page">
      <div className="page-intro">
        <h1>Consult knowledge</h1>
      </div>
      <div className="library-toolbar">
        <div className="search-control">
          <Icon name="search" />
          <input type="search" aria-label="Search Persona Library" placeholder="Search by name, description, or contributor" value={libraryQuery} onChange={e => setLibraryQuery(e.target.value)} />
        </div>
        <select aria-label="Filter by kind" value={discipline} onChange={e => setDiscipline(e.target.value)}>
          <option value="">All</option><option value="individual">Individual</option><option value="team">Team</option></select>
      </div>
      {loading && <p role="status">Loading personas…</p>}
      {error && <p role="alert">{error} <button onClick={() => void reload()}>Retry</button></p>}
      <p className="results-count">{filtered.length} personas</p>
      <div className="persona-grid">{filtered.map((p, i) => <article className="persona-card" key={p.id}>
        <div className="persona-card-top">
          <span className={`persona-tile tile-${i % 3}`}>
            <Icon name={p.kind === "individual" ? "knowledge" : "library"} />
          </span>
          <span className="type-tag">{p.kind === "individual" ? "Individual" : "Team"}</span>
        </div>
        <p className="eyebrow">{p.paused ? "Unavailable right now" : p.published ? "Published" : "Not published"}</p>
        <h2>{p.name}</h2>
        <p>{p.description}</p>
        <div className="expertise-tags">{p.contributors.map(c => <span key={c.id}>{c.full_name}</span>)}</div>
        <div className="card-actions">
          <button onClick={() => setDetailId(p.id)}>View details</button>
          <button disabled={!p.published || p.paused} title={p.paused ? "This persona is unavailable right now, we're working on the issue" : undefined} onClick={() => choose(p)}>Open in Chat <Icon name="arrow" />
          </button>
        </div>
      </article>)}</div>{!loading && !error && !filtered.length && <div className="workspace-empty persona-empty" role="status">
        <h2>No matching personas</h2>
        <p>No personas match your current filters. Try a different name, area of expertise, or discipline.</p>
        <button type="button" className="primary" onClick={() => { setLibraryQuery(""); setDiscipline(""); }}>Clear filters</button>
      </div>}</main>{detail && <PersonaDetailsDialog key={detail.id} persona={detail} onClose={() => setDetailId(null)} onChoose={choose} onChanged={() => void reload()} />}
    </>;
}
