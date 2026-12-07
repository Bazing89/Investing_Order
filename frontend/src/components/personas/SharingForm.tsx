import { useEffect, useState } from "react";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import type { Availability, Colleague, PersonaDetail, Sharing, SharingUpdate } from "../../api/personas";
import { blockersIn, type PersonaBlockers } from "../../api/admin";
import { ApiError } from "../../api/client";

const OPTIONS: { id: Availability; label: string; hint: string }[] = [
  { id: "private", label: "Private", hint: "Only you, the people it's built from, and admins." },
  { id: "named", label: "Named colleagues", hint: "Only the colleagues you pick below." },
  // regular users only see team personas shared with everyone (backend services/roles.py)
  { id: "everyone", label: "Everyone in this application", hint: "Every signed-in colleague for a team persona. Executives and admins for an individual one." },
];

export function describeSharing(sharing: Pick<Sharing, "availability" | "users">) {
  if (sharing.availability === "everyone") return "everyone in this application";
  if (sharing.availability === "private") return "only you, its contributors and admins";
  const names = sharing.users.map(u => u.name || u.email);
  return names.length <= 3 ? names.join(", ") : `${names.slice(0, 3).join(", ")} and ${names.length - 3} more`;
}

export function ColleaguePicker({ picked, onChange, disabled }: {
  picked: Colleague[];
  onChange: (next: Colleague[]) => void;
  disabled: boolean;
}) {
  const api = useAuthenticatedApi();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Colleague[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    const term = query.trim();
    if (term.length < 2) { setResults([]); return; }
    let active = true;
    const timer = window.setTimeout(() => {
      api<Colleague[]>(`/api/users/search?q=${encodeURIComponent(term)}`)
        .then(found => { if (active) { setResults(found); setError(""); } })
        .catch(err => { if (active) setError(String(err)); });
    }, 250);
    return () => { active = false; window.clearTimeout(timer); };
  }, [api, query]);
  const chosen = new Set(picked.map(u => u.user_id));
  return <div className="colleague-picker">
    <div className="colleague-chips">{picked.map(u => <span key={u.user_id}>
      {u.name || u.email}
      <button type="button" aria-label={`Remove ${u.name || u.email}`} disabled={disabled}
        onClick={() => onChange(picked.filter(p => p.user_id !== u.user_id))}>×</button>
    </span>)}</div>
    <input type="search" placeholder="Search colleagues by name or email" aria-label="Search colleagues"
      value={query} disabled={disabled} onChange={event => setQuery(event.target.value)} />
    {error && <p role="alert">{error}</p>}
    {query.trim().length >= 2 && <ul className="colleague-results">
      {results.filter(u => !chosen.has(u.user_id)).map(u => <li key={u.user_id}>
        <button type="button" disabled={disabled} onClick={() => { onChange([...picked, u]); setQuery(""); }}>
          <strong>{u.name || u.email}</strong>{u.name && <small>{u.email}</small>}
        </button>
      </li>)}
      {!results.length && !error && <li className="colleague-empty">No colleagues match.</li>}
    </ul>}
  </div>;
}

// publish: approves and publishes the persona's draft with this availability (the Sharing step).
// update: only changes who can consult it (the persona library).
// onBlocked: when the save was refused because someone it'd be shared with can't open a
// source, and the backend said which (admins only), the admin page offers to grant those
export function SharingForm({ personaId, mode, onSaved, onBlocked }: {
  personaId: number;
  mode: "publish" | "update";
  onSaved: (sharing: Sharing, persona?: PersonaDetail) => void;
  onBlocked?: (body: SharingUpdate, blockers: PersonaBlockers) => void;
}) {
  const api = useAuthenticatedApi();
  const [availability, setAvailability] = useState<Availability | null>(null);
  const [picked, setPicked] = useState<Colleague[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api<Sharing>(`/api/personas/${personaId}/sharing`)
      .then(current => {
        if (!active) return;
        // nothing is preselected before it's first made available: the choice is deliberate
        if (current.published || mode === "update") setAvailability(current.availability);
        setPicked(current.users);
        setLoaded(true);
      })
      .catch(err => { if (active) { setError(String(err)); setLoaded(true); } });
    return () => { active = false; };
  }, [api, personaId, mode]);

  const ready = availability !== null && (availability !== "named" || picked.length > 0);

  async function submit() {
    if (!ready || busy || availability === null) return;
    const body: SharingUpdate = { availability, ...(availability === "named" ? { user_ids: picked.map(u => u.user_id) } : {}) };
    setBusy(true);
    setError("");
    try {
      if (mode === "publish") {
        const persona = await api<PersonaDetail>(`/api/personas/${personaId}/make-available`, { method: "POST", body });
        onSaved({ availability, published: true, users: availability === "named" ? picked : [] }, persona);
      } else {
        onSaved(await api<Sharing>(`/api/personas/${personaId}/sharing`, { method: "PUT", body }));
      }
    } catch (err) {
      const blockers = err instanceof ApiError && err.status === 409 ? blockersIn(err.detail) : null;
      if (blockers && onBlocked) onBlocked(body, blockers);
      else setError(String(err));
    }
    finally { setBusy(false); }
  }

  if (!loaded) return <p role="status">Loading sharing settings…</p>;
  return <form className="sharing-form" onSubmit={event => { event.preventDefault(); void submit(); }}>
    <fieldset disabled={busy}>
      <legend>Who can consult this persona?</legend>
      {OPTIONS.map(option => <label key={option.id} className={availability === option.id ? "selected" : undefined}>
        <input type="radio" name={`availability-${personaId}`} checked={availability === option.id}
          onChange={() => setAvailability(option.id)} />
        <span><strong>{option.label}</strong><small>{option.hint}</small></span>
      </label>)}
    </fieldset>
    {availability === "named" && <ColleaguePicker picked={picked} onChange={setPicked} disabled={busy} />}
    {error && <p role="alert">{error}</p>}
    <button type="submit" className="primary" disabled={!ready || busy}>
      {busy ? "Saving…" : mode === "publish" ? "Make available" : "Save sharing"}
    </button>
  </form>;
}
