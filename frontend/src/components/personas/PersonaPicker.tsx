import { useRef, useState } from "react";
import { usePersonas } from "../../hooks/usePersonas";
import type { Persona } from "../../api/personas";
import { useWorkspaceState } from "../../workspace/WorkspaceState";
import { navigate } from "../../routing/routes";
import { useDismissable } from "../../hooks/useDismissable";
import { Icon } from "../ui/Icon";
import { useChatSession } from "../../workspace/ChatSession";
import { personaIcon } from "../layout/PersonaIcon";
export function PersonaPicker() {
  const { persona, setPersona, pickerQuery: query, setPickerQuery: setQuery } = useWorkspaceState();
  const chat = useChatSession();
  const { personas, loading, error, reload } = usePersonas();
  // A chat keeps the persona it started with; switching needs a new chat.
  const locked = !!chat?.personaLocked || !!chat?.isLoading;
  const selectedId = locked ? chat?.chatPersona : persona?.id;
  const selected = personas.find(p => p.id === selectedId);
  const unavailable = selectedId != null && !loading && !error && !selected?.published;
  const shown = selectedId != null ? selected?.name || (persona?.id === selectedId ? persona.name : "Selected persona") : locked ? "No persona selected" : "Choose a persona";
  // the same icon as the chat's row in Recents: one person, a team, or all documents. a persona
  // that isn't in the list any more shows as one person
  const kind = selected?.kind ?? (persona?.id === selectedId ? persona?.kind : undefined);
  const icon = personaIcon(selectedId ?? null, kind ?? null) ?? "person";
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  useDismissable(open, () => setOpen(false), containerRef);
  const choose = (p: Persona) => { setPersona(p); setOpen(false); navigate("chat"); };
  const filtered = personas.filter(p => p.published).filter(p => `${p.name} ${p.kind}`.toLowerCase().includes(query.toLowerCase()));
  return <div className="persona-picker" ref={containerRef}>
    <button className="persona-trigger" aria-expanded={open && !locked} disabled={locked}
      title={locked ? "Start a new chat to use a different persona" : undefined} onClick={() => setOpen(!open)}>
      <span className="persona-mini">
        <Icon name={icon} />
      </span>
      <span>{shown}<small>{unavailable ? "Persona unavailable — start a new chat to switch" : locked ? "Fixed for this chat · start a new chat to switch" : null}</small>
      </span>
      <svg className="persona-chevron" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="m6 8 4 4 4-4" />
      </svg>
    </button>{open && !locked && <div className="persona-dropdown">
      <input autoFocus type="search" aria-label="Search personas" placeholder="Search personas…" value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => {
        if (e.key === "ArrowDown") {
          e.preventDefault();
          containerRef.current?.querySelector<HTMLButtonElement>(".persona-option")?.focus();
        }
      }} />
      <div className="persona-options">
      {loading && <p role="status">Loading personas…</p>}
      {error && <p role="alert">{error} <button onClick={() => void reload()}>Retry</button></p>}
      {filtered.map(p => <button className="persona-option" key={p.id} onClick={() => choose(p)} onKeyDown={e => {
        const target = e.currentTarget; if (e.key === "ArrowDown") {
          e.preventDefault();
          (target.nextElementSibling as HTMLElement)?.focus();
        } if (e.key === "ArrowUp") {
          e.preventDefault();
          (target.previousElementSibling as HTMLElement)?.focus();
        }
      }}>
        <strong>{p.name}</strong>
        <small>{p.kind === "individual" ? "Individual" : "Team"}</small>
      </button>)}{!loading && !error && !filtered.length && <div className="picker-empty" role="status"><strong>No matching personas</strong><p>Try a different name or discipline.</p><button type="button" className="clear-search" onClick={() => { setQuery(""); containerRef.current?.querySelector("input")?.focus(); }}>Clear search</button></div>}</div>
    </div>}</div>;
}
