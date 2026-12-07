import { useEffect, useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import type { NewPersona, PersonaDetail } from "../../api/personas";
import type { DocumentRecord } from "../../types";
import { Dialog } from "../ui/Dialog";
import { Icon } from "../ui/Icon";
import { describeSharing, SharingForm } from "./SharingForm";

const message = (err: unknown) => err instanceof Error ? err.message : String(err);

// Admins write a persona by hand: its name, what it covers, the documents it answers
// from and the profile colleagues read. it's saved as a private draft, then shared straight away
// when they may sign it off (one built from nobody but themselves, or any persona for an admin).
// otherwise an admin signs it off first (backend persona_access.may_review)
export function NewPersonaDialog({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const api = useAuthenticatedApi();
  const { user } = useAuth();
  const employeeId = user?.employee_id ?? null;
  const [name, setName] = useState("");
  const [kind, setKind] = useState<NewPersona["kind"]>("individual");
  const [description, setDescription] = useState("");
  const [mine, setMine] = useState(employeeId !== null);
  const [profile, setProfile] = useState("");
  const [documents, setDocuments] = useState<DocumentRecord[] | null>(null);
  const [filter, setFilter] = useState("");
  const [sources, setSources] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<PersonaDetail | null>(null);
  const [shared, setShared] = useState("");

  useEffect(() => {
    let active = true;
    api<DocumentRecord[]>("/api/documents")
      .then(found => { if (active) setDocuments(found); })
      .catch(err => { if (active) { setDocuments([]); setError(message(err)); } });
    return () => { active = false; };
  }, [api]);

  const term = filter.trim().toLowerCase();
  const shown = (documents ?? []).filter(d => `${d.title} ${d.filename} ${d.employee.full_name}`.toLowerCase().includes(term));
  const toggle = (id: number) => setSources(current => current.includes(id) ? current.filter(s => s !== id) : [...current, id]);
  const ready = name.trim() !== "" && profile.trim() !== "";

  async function create() {
    if (!ready || busy) return;
    const body: NewPersona = {
      name: name.trim(), kind, description: description.trim() || null,
      contributor_ids: mine && employeeId !== null ? [employeeId] : [], source_ids: sources, profile,
    };
    setBusy(true);
    setError("");
    try {
      setCreated(await api<PersonaDetail>("/api/personas", { method: "POST", body }));
      onCreated();
    } catch (err) { setError(message(err)); }
    finally { setBusy(false); }
  }

  return <Dialog label="New persona" closeLabel="Close new persona" onClose={() => { if (!busy) onClose(); }}>
    <p className="eyebrow">NEW PERSONA</p>
    {created ? <div className="new-persona-saved">
      <h2>{created.name}</h2>
      <p role="status">Saved as a private draft. Only you, the people it's built from and admins can see it.</p>
      {shared
        ? <p role="status">Now available to {shared}.</p>
        : created.can_review
          ? <SharingForm personaId={created.id} mode="publish" onSaved={result => { setShared(describeSharing(result)); onCreated(); }} />
          : <p>It isn't built from your own knowledge, so an admin signs it off before it can go live. It stays private until then.</p>}
      <button type="button" className="primary" onClick={onClose}>Done</button>
    </div> : <form className="new-persona-form" onSubmit={event => { event.preventDefault(); void create(); }}>
      <h2>Create a persona</h2>
      <fieldset disabled={busy}>
        <label>Name
          <input data-dialog-focus required maxLength={200} placeholder="e.g. Executive Strategy Guide" value={name} onChange={e => setName(e.target.value)} />
        </label>
        <label>Type
          <select value={kind} onChange={e => setKind(e.target.value as NewPersona["kind"])}>
            <option value="individual">Individual: one person's knowledge</option>
            <option value="team">Team: a sector or group</option>
          </select>
        </label>
        <label><span>What it covers <small>Optional</small></span>
          <textarea rows={2} maxLength={2000} value={description} onChange={e => setDescription(e.target.value)} />
        </label>
        {employeeId !== null && <label className="new-persona-check">
          <input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)} />
          <span><strong>Built from my own knowledge</strong><small>You review its drafts, so you can make it available yourself. Without it, an admin signs it off.</small></span>
        </label>}
        <div className="new-persona-sources">
          <span className="new-persona-label">Sources <small>{sources.length} picked</small></span>
          <div className="search-control"><Icon name="search" />
            <input type="search" aria-label="Search documents" placeholder="Search documents" value={filter} onChange={e => setFilter(e.target.value)} />
          </div>
          {documents === null ? <p role="status">Loading documents…</p> : <ul>
            {shown.map(d => <li key={d.id}><label className="new-persona-check">
              <input type="checkbox" checked={sources.includes(d.id)} onChange={() => toggle(d.id)} />
              <span><strong>{d.title}</strong><small>{d.employee.full_name} · {d.confidentiality === "public" ? "Public" : "Private"}</small></span>
            </label></li>)}
            {!shown.length && <li className="colleague-empty">No documents match.</li>}
          </ul>}
          <small>It answers each colleague only from the documents everyone it's shared with can open.</small>
        </div>
        <label>Profile
          <textarea required rows={8} maxLength={50000} placeholder="Who this is, what they know and how they work. Colleagues read this before they chat." value={profile} onChange={e => setProfile(e.target.value)} />
        </label>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      <div className="confirmation-actions">
        <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
        <button type="submit" className="primary" disabled={!ready || busy}>{busy ? "Creating…" : "Create persona"}</button>
      </div>
    </form>}
  </Dialog>;
}
