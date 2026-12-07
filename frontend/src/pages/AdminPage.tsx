import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Dialog } from "../components/ui/Dialog";
import { useAuth } from "../auth/AuthContext";
import { useAuthenticatedApi } from "../auth/useAuthenticatedApi";
import { ROLES, isAdmin, roleName, type Role } from "../auth/roles";
import { ColleaguePicker, SharingForm } from "../components/personas/SharingForm";
import { ImportPersonasDialog } from "../components/personas/ImportPersonasDialog";
import { Icon } from "../components/ui/Icon";
import type { Colleague, SharingUpdate } from "../api/personas";
import {
  isPublic,
  type AdminDocument, type AdminPersona, type AdminUser, type DocumentAccess, type Granted, type LogPage, type Page,
  type PersonaBlockers, type UserAccess,
} from "../api/admin";
import "../styles/admin.css";

type Tab = "people" | "documents" | "personas" | "log";
const TABS: { id: Tab; label: string }[] = [
  { id: "people", label: "People" }, { id: "documents", label: "Documents" },
  { id: "personas", label: "Personas" }, { id: "log", label: "Access log" },
];
const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const who = (person: { name: string | null; email: string }) => person.name || person.email;
// grants from before the admin page have no date or granter
const given = (grant: Granted) => grant.granted_at
  ? `Given ${when(grant.granted_at)}${grant.granted_by ? ` by ${grant.granted_by}` : ""}`
  : "Given before the admin page";

// a list from the admin api: filtered by q, 50 at a time, "Show more" adds the next 50. only the
// newest request counts: a slow answer for an older search never replaces a newer one
function usePaged<T>(path: string, q: string) {
  const api = useAuthenticatedApi();
  const [items, setItems] = useState<T[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const latest = useRef(0);
  const load = useCallback(async (offset: number) => {
    const request = ++latest.current;
    setLoading(true);
    try {
      const page = await api<Page<T>>(`${path}?limit=50&offset=${offset}${q.trim() ? "&q=" + encodeURIComponent(q.trim()) : ""}`);
      if (request !== latest.current) return;
      setItems(current => offset ? [...current, ...page.items] : page.items);
      setTotal(page.total);
      setError("");
    } catch (err) { if (request === latest.current) setError(String(err)); }
    finally { if (request === latest.current) setLoading(false); }
  }, [api, path, q]);
  useEffect(() => {
    const timer = window.setTimeout(() => void load(0), 250);
    return () => window.clearTimeout(timer);
  }, [load]);
  return { items, setItems, total, loading, error, reload: () => load(0), more: () => load(items.length) };
}

function SearchBox({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <div className="search-control"><Icon name="search" /><input type="search" aria-label={label} placeholder={label} value={value} onChange={e => onChange(e.target.value)} /></div>;
}

function ShowMore({ shown, total, loading, onClick }: { shown: number; total: number; loading: boolean; onClick: () => void }) {
  if (shown >= total) return null;
  return <button type="button" className="admin-more" disabled={loading} onClick={onClick}>Show more ({total - shown} left)</button>;
}

// ----people----

function PersonAccess({ person, onClose }: { person: AdminUser; onClose: () => void }) {
  const api = useAuthenticatedApi();
  const [access, setAccess] = useState<UserAccess | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => api<UserAccess>(`/api/admin/users/${person.user_id}/access`)
    .then(setAccess).catch(err => setError(String(err))), [api, person.user_id]);
  useEffect(() => { void load(); }, [load]);
  async function revoke(documentId: number) {
    try {
      await api(`/api/admin/documents/${documentId}/access/${person.user_id}`, { method: "DELETE" });
      await load();
    } catch (err) { setError(String(err)); }
  }
  return <section className="admin-panel" aria-label={`What ${who(person)} was given`}>
    <div className="admin-panel-heading"><h2>Shared with {who(person)}</h2><button type="button" onClick={onClose}>Close</button></div>
    {error && <p role="alert">{error}</p>}
    {!access ? <p role="status">Loading…</p> : <>
      <h3>Documents</h3>
      {access.documents.length ? <ul className="admin-grants">{access.documents.map(d => <li key={d.id}>
        <span><strong>{d.title}</strong><small>{given(d)}</small></span>
        <button type="button" onClick={() => void revoke(d.id)} aria-label={`Take away access to ${d.title}`}>Take away</button>
      </li>)}</ul> : <p className="admin-empty">No documents shared by name.</p>}
      <h3>Personas</h3>
      {access.personas.length ? <ul className="admin-grants">{access.personas.map(p => <li key={p.id}>
        <span><strong>{p.name}</strong><small>{given(p)}</small></span>
      </li>)}</ul> : <p className="admin-empty">No personas shared by name.</p>}
      <p className="admin-hint">Their own uploads, their role and anything public aren't listed: only what was shared with them by name.</p>
    </>}
  </section>;
}

function People() {
  const api = useAuthenticatedApi();
  const { user, refreshUser } = useAuth();
  const [q, setQ] = useState("");
  const people = usePaged<AdminUser>("/api/admin/users", q);
  const [open, setOpen] = useState<AdminUser | null>(null);
  const [leaving, setLeaving] = useState<AdminUser | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [changed, setChanged] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  async function changeRole(person: AdminUser, role: Role) {
    const myself = person.user_id === user?.user_id;
    if (myself && role !== "admin"
      && !window.confirm("You'll lose access to this page. Step down as admin?")) return;
    setChanged(null);
    setSaving(person.user_id);
    setNotice("");
    try {
      const saved = await api<AdminUser>(`/api/admin/users/${person.user_id}/role`, { method: "PUT", body: { role } });
      // stepped down: reload who's signed in, so this page and the admin link go away
      if (myself) { await refreshUser(); return; }
      people.setItems(items => items.map(p => p.user_id === saved.user_id ? saved : p));
      setChanged(saved.user_id);
      setNotice(`${who(saved)} is now ${roleName(saved.role)}.`);
    } catch (err) { setNotice(String(err)); }
    finally { setSaving(null); }
  }
  // closes the account of someone who left the company, or opens it again. their documents and
  // personas stay either way. your own is closed from the account menu instead
  async function changeAccount(person: AdminUser, active: boolean) {
    setChanged(null);
    setSaving(person.user_id);
    setNotice("");
    try {
      const saved = await api<AdminUser>(`/api/admin/users/${person.user_id}/account`, { method: "PUT", body: { active } });
      people.setItems(items => items.map(p => p.user_id === saved.user_id ? saved : p));
      setChanged(saved.user_id);
      setNotice(active ? `${who(saved)} can sign in again.` : `${who(saved)} has left the company. Their documents and personas stay.`);
    } catch (err) { setNotice(String(err)); }
    finally { setSaving(null); }
  }
  return <>
    <div className="library-toolbar admin-toolbar"><SearchBox label="Search people by name or email" value={q} onChange={setQ} /><span className="admin-count">{people.total} people</span></div>
    {notice && <p className="admin-notice" role="status">{notice}</p>}
    {people.error && <p role="alert">{people.error} <button type="button" onClick={() => void people.reload()}>Retry</button></p>}
    <div className="admin-table-scroll"><table className="admin-table">
      <thead><tr><th scope="col">Name</th><th scope="col">Email</th><th scope="col">Role</th><th scope="col">Status</th><th scope="col">Joined</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
      <tbody>{people.items.map(p => <tr key={p.user_id} data-changed={changed === p.user_id || undefined}>
        <th scope="row">{p.name || "—"}</th>
        <td>{p.email}</td>
        <td><select aria-label={`Role for ${who(p)}`} value={p.role} disabled={saving !== null} onChange={e => void changeRole(p, e.target.value as Role)}>
          {ROLES.map(r => <option key={r.id} value={r.id}>{r.label}</option>)}
        </select></td>
        <td className="admin-account-status"><span className="type-tag admin-status">{p.left_at ? `Left ${new Date(p.left_at).toLocaleDateString()}` : "Active"}</span></td>
        <td>{new Date(p.date_created).toLocaleDateString()}</td>
        <td><div className="admin-actions">
          <button type="button" onClick={() => setOpen(p)}>What's shared</button>
          {p.left_at
            ? <button type="button" disabled={saving !== null} onClick={() => void changeAccount(p, true)}>Reopen account</button>
            : p.user_id !== user?.user_id && <button type="button" disabled={saving !== null} onClick={() => setLeaving(p)}>Mark as left</button>}
        </div></td>
      </tr>)}
      {!people.loading && !people.items.length && <tr><td colSpan={6} className="admin-empty">No one matches.</td></tr>}</tbody>
    </table></div>
    <ShowMore shown={people.items.length} total={people.total} loading={people.loading} onClick={() => void people.more()} />
    {leaving && createPortal(<Dialog centered label="Mark as left?" closeLabel="Close confirmation" onClose={() => setLeaving(null)}>
      <h2>Mark {who(leaving)} as left?</h2>
      <p>They will lose sign-in access until you reopen their account. Their documents and personas will stay available.</p>
      <div className="confirmation-actions">
        <button type="button" data-dialog-focus onClick={() => setLeaving(null)}>Cancel</button>
        <button type="button" className="confirm-delete" onClick={() => {
          setLeaving(null);
          void changeAccount(leaving, false);
        }}>Mark as left</button>
      </div>
    </Dialog>, document.body)}
    {open && <PersonAccess key={open.user_id} person={open} onClose={() => setOpen(null)} />}
  </>;
}

// ----documents----

function DocumentGrants({ doc, onSaved, onClose }: { doc: AdminDocument; onSaved: (count: number) => void; onClose: () => void }) {
  const api = useAuthenticatedApi();
  const [picked, setPicked] = useState<Colleague[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  useEffect(() => {
    let active = true;
    api<DocumentAccess>(`/api/admin/documents/${doc.id}/access`)
      .then(access => { if (active) setPicked(access.users); })
      .catch(err => { if (active) setMessage(String(err)); });
    return () => { active = false; };
  }, [api, doc.id]);
  async function save() {
    if (!picked) return;
    setBusy(true);
    setMessage("");
    try {
      const access = await api<DocumentAccess>(`/api/admin/documents/${doc.id}/access`, { method: "PUT", body: { user_ids: picked.map(u => u.user_id) } });
      setPicked(access.users);
      onSaved(access.users.length);
      setMessage("Saved.");
    } catch (err) { setMessage(String(err)); }
    finally { setBusy(false); }
  }
  return <section className="admin-panel" aria-label={`Who can open ${doc.title}`}>
    <div className="admin-panel-heading"><h2>Who can open {doc.title}</h2><button type="button" onClick={onClose}>Close</button></div>
    <p className="admin-hint">{isPublic(doc.confidentiality)
      ? "It's public, so everyone can open it. People added here keep access if it's made private."
      : `Private: its owner${doc.uploader ? ` (${who(doc.uploader)})` : ""}, ${doc.employee.full_name}, admins, and the people below.`}</p>
    {!picked ? <p role="status">Loading…</p> : <>
      <ColleaguePicker picked={picked} onChange={setPicked} disabled={busy} />
      <button type="button" className="primary" disabled={busy} onClick={() => void save()}>{busy ? "Saving…" : "Save access"}</button>
    </>}
    {message && <p role="status">{message}</p>}
  </section>;
}

function Documents() {
  const api = useAuthenticatedApi();
  const [q, setQ] = useState("");
  const docs = usePaged<AdminDocument>("/api/admin/documents", q);
  const [open, setOpen] = useState<AdminDocument | null>(null);
  const [notice, setNotice] = useState("");
  const [changed, setChanged] = useState<number | null>(null);
  async function setPrivacy(doc: AdminDocument, confidentiality: "public" | "private") {
    setChanged(null);
    setNotice("");
    try {
      await api(`/api/documents/${doc.id}`, { method: "PATCH", body: { confidentiality } });
      docs.setItems(items => items.map(d => d.id === doc.id ? { ...d, confidentiality } : d));
      setChanged(doc.id);
      setNotice(`${doc.title} is now ${confidentiality}.`);
    } catch (err) { setNotice(String(err)); }
  }
  return <>
    <div className="library-toolbar admin-toolbar"><SearchBox label="Search documents, people or owners" value={q} onChange={setQ} /><span className="admin-count">{docs.total} documents</span></div>
    {notice && <p className="admin-notice" role="status">{notice}</p>}
    {docs.error && <p role="alert">{docs.error} <button type="button" onClick={() => void docs.reload()}>Retry</button></p>}
    <div className="admin-table-scroll"><table className="admin-table">
      <thead><tr><th scope="col">Document</th><th scope="col">About</th><th scope="col">Owner</th><th scope="col">Privacy</th><th scope="col">Shared with</th><th scope="col"><span className="sr-only">Access</span></th></tr></thead>
      <tbody>{docs.items.map(d => <tr key={d.id} data-changed={changed === d.id || undefined}>
        <th scope="row">{d.title}<small>{d.filename}</small></th>
        <td>{d.employee.full_name}</td>
        <td>{d.uploader ? who(d.uploader) : "—"}</td>
        <td><select aria-label={`Privacy of ${d.title}`} value={isPublic(d.confidentiality) ? "public" : "private"} onChange={e => void setPrivacy(d, e.target.value as "public" | "private")}>
          <option value="private">Private</option><option value="public">Public</option>
        </select></td>
        <td>{d.grant_count ? `${d.grant_count} ${d.grant_count === 1 ? "person" : "people"}` : "—"}</td>
        <td><button type="button" onClick={() => setOpen(d)}>Manage access</button></td>
      </tr>)}
      {!docs.loading && !docs.items.length && <tr><td colSpan={6} className="admin-empty">No documents match.</td></tr>}</tbody>
    </table></div>
    <ShowMore shown={docs.items.length} total={docs.total} loading={docs.loading} onClick={() => void docs.more()} />
    {open && <DocumentGrants key={open.id} doc={open} onClose={() => setOpen(null)}
      onSaved={count => { setChanged(open.id); docs.setItems(items => items.map(d => d.id === open.id ? { ...d, grant_count: count } : d)); }} />}
  </>;
}

// ----personas----

const SHARED: Record<AdminPersona["availability"], string> = { private: "Only its owner and contributors", named: "Named colleagues", everyone: "Everyone" };
const status = (p: AdminPersona) => p.paused ? "Paused" : p.published ? "Published" : "Draft";

// the sources someone who'd see the persona can't open, and the fix: grants for everyone missing
// one, or (shared with everyone) making each document public, one at a time
function SourceAccess({ persona, version, onFixed }: { persona: AdminPersona; version: number; onFixed: () => void }) {
  const api = useAuthenticatedApi();
  const [blockers, setBlockers] = useState<PersonaBlockers | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    api<PersonaBlockers>(`/api/admin/personas/${persona.id}/blockers`)
      .then(found => { if (active) { setBlockers(found); setError(""); } })
      .catch(err => { if (active) setError(String(err)); });
    return () => { active = false; };
  }, [api, persona.id, version]);
  async function fix(run: () => Promise<PersonaBlockers | unknown>) {
    setBusy(true);
    setError("");
    try {
      await run();
      setBlockers(await api<PersonaBlockers>(`/api/admin/personas/${persona.id}/blockers`));
      onFixed();
    } catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }
  return <section className="admin-panel" aria-label="Missing source access">
    <h3>Missing source access</h3>
    {error && <p role="alert">{error}</p>}
    {!blockers ? !error && <p role="status">Checking its sources…</p>
      : !blockers.documents.length ? <p className="admin-empty">Everyone who can see it can open every source{blockers.revision ? ` of version ${blockers.revision}` : ""}.</p>
      : <>
        <p className="admin-hint">{blockers.everyone
          ? "It's shared with everyone, so its sources have to be public. Make each one public, or share the persona with fewer people."
          : `Version ${blockers.revision} was built from documents some of the people who can see it can't open.`}</p>
        <ul className="admin-grants">{blockers.documents.map(d => <li key={d.id}>
          <span><strong>{d.title}</strong><small>{blockers.everyone ? "Private" : "Can't open it: " + d.missing.map(who).join(", ")}</small></span>
          {blockers.everyone && <button type="button" disabled={busy} aria-label={`Make ${d.title} public`}
            onClick={() => void fix(() => api(`/api/documents/${d.id}`, { method: "PATCH", body: { confidentiality: "public" } }))}>Make public</button>}
        </li>)}</ul>
        {!blockers.everyone && <button type="button" className="primary" disabled={busy}
          onClick={() => void fix(() => api<PersonaBlockers>(`/api/admin/personas/${persona.id}/grant-sources`, { method: "POST" }))}>
          {busy ? "Granting…" : "Grant all"}</button>}
      </>}
  </section>;
}

// a sharing change that was refused because some of the people it adds can't open a source of
// the persona: grant them those documents and share it in one go. shared with everyone, each
// source has to be made public instead, then it can be shared again
function SharingBlocked({ persona, body, blockers, onDone, onCancel }: {
  persona: AdminPersona;
  body: SharingUpdate;
  blockers: PersonaBlockers;
  onDone: () => void;
  onCancel: () => void;
}) {
  const api = useAuthenticatedApi();
  const [left, setLeft] = useState(blockers.documents);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(step: () => Promise<unknown>, after?: () => void) {
    setBusy(true);
    setError("");
    try { await step(); if (after) after(); else onDone(); }
    catch (err) { setError(String(err)); }
    finally { setBusy(false); }
  }
  const grantAndShare = () => run(() => api(`/api/admin/personas/${persona.id}/grant-sources`, { method: "POST", body }));
  const share = () => run(() => api(`/api/personas/${persona.id}/sharing`, { method: "PUT", body }));
  const makePublic = (id: number) => run(
    () => api(`/api/documents/${id}`, { method: "PATCH", body: { confidentiality: "public" } }),
    () => setLeft(docs => docs.filter(d => d.id !== id)),
  );
  return <section className="admin-panel" aria-label="Before it can be shared">
    <div className="admin-panel-heading"><h3>Before it can be shared</h3><button type="button" disabled={busy} onClick={onCancel}>Cancel</button></div>
    <p className="admin-hint">{blockers.everyone
      ? "Shared with everyone, its sources have to be public. Make each one public, then share it."
      : "Some of the people it would be shared with can't open these sources."}</p>
    {error && <p role="alert">{error}</p>}
    {left.length > 0 && <ul className="admin-grants">{left.map(d => <li key={d.id}>
      <span><strong>{d.title}</strong><small>{blockers.everyone ? "Private" : "Can't open it: " + d.missing.map(who).join(", ")}</small></span>
      {blockers.everyone && <button type="button" disabled={busy} aria-label={`Make ${d.title} public`} onClick={() => void makePublic(d.id)}>Make public</button>}
    </li>)}</ul>}
    {blockers.everyone
      ? <button type="button" className="primary" disabled={busy || left.length > 0} onClick={() => void share()}>Share with everyone</button>
      : <button type="button" className="primary" disabled={busy} onClick={() => void grantAndShare()}>{busy ? "Granting…" : "Grant these and share"}</button>}
  </section>;
}

function Personas() {
  const [q, setQ] = useState("");
  const [importing, setImporting] = useState(false);
  const personas = usePaged<AdminPersona>("/api/admin/personas", q);
  // by id, so the panel shows the row as the list reloads it (paused or not, say)
  const [openId, setOpenId] = useState<number | null>(null);
  const open = personas.items.find(p => p.id === openId) ?? null;
  // a sharing change refused for missing source access, with what's missing
  const [blocked, setBlocked] = useState<{ body: SharingUpdate; blockers: PersonaBlockers } | null>(null);
  const setOpen = (p: AdminPersona | null) => { setOpenId(p?.id ?? null); setBlocked(null); };
  // bumped after a sharing change, so the form and the missing source access load again
  const [version, setVersion] = useState(0);
  const changed = () => { setBlocked(null); setVersion(v => v + 1); void personas.reload(); };
  return <>
    <div className="library-toolbar admin-toolbar"><SearchBox label="Search personas or owners" value={q} onChange={setQ} /><span className="admin-count">{personas.total} personas</span>
      <button type="button" onClick={() => setImporting(true)}>Import persona</button>
    </div>
    {personas.error && <p role="alert">{personas.error} <button type="button" onClick={() => void personas.reload()}>Retry</button></p>}
    <div className="admin-table-scroll"><table className="admin-table">
      <thead><tr><th scope="col">Persona</th><th scope="col">Owner</th><th scope="col">Shared with</th><th scope="col">Status</th><th scope="col"><span className="sr-only">Manage</span></th></tr></thead>
      <tbody>{personas.items.map(p => <tr key={p.id}>
        <th scope="row">{p.name}<small>{p.kind === "team" ? "Team" : "Individual"}{p.contributors.length ? " · " + p.contributors.join(", ") : ""}</small></th>
        <td>{p.owner ? who(p.owner) : "—"}</td>
        <td>{SHARED[p.availability]}{p.availability === "named" ? ` (${p.grant_count})` : ""}</td>
        <td><span className={p.paused ? "type-tag admin-status admin-status-paused" : "type-tag admin-status"}>{status(p)}</span></td>
        <td><button type="button" onClick={() => setOpen(p)}>Manage</button></td>
      </tr>)}
      {!personas.loading && !personas.items.length && <tr><td colSpan={5} className="admin-empty">No personas match.</td></tr>}</tbody>
    </table></div>
    <ShowMore shown={personas.items.length} total={personas.total} loading={personas.loading} onClick={() => void personas.more()} />
    {open && <section key={open.id} className="admin-panel" aria-label={`Manage ${open.name}`}>
      <div className="admin-panel-heading"><h2>{open.name}</h2><button type="button" onClick={() => setOpen(null)}>Close</button></div>
      {open.paused && <p className="admin-notice" role="status">Paused: it isn't answering until everyone who can see it can open its sources.</p>}
      <SharingForm key={version} personaId={open.id} mode="update" onSaved={changed}
        onBlocked={(body, blockers) => setBlocked({ body, blockers })} />
      {blocked && <SharingBlocked persona={open} {...blocked} onDone={changed} onCancel={() => setBlocked(null)} />}
      <SourceAccess persona={open} version={version} onFixed={changed} />
    </section>}
    {importing && <ImportPersonasDialog onClose={() => setImporting(false)} onImported={() => void personas.reload()} />}
  </>;
}

// ----the access log----

function AccessLog() {
  const api = useAuthenticatedApi();
  const [log, setLog] = useState<LogPage>({ items: [], next_before: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async (before: number | null) => {
    setLoading(true);
    try {
      const page = await api<LogPage>(`/api/admin/log${before ? "?before=" + before : ""}`);
      setLog(current => ({ items: before ? [...current.items, ...page.items] : page.items, next_before: page.next_before }));
      setError("");
    } catch (err) { setError(String(err)); }
    finally { setLoading(false); }
  }, [api]);
  useEffect(() => { void load(null); }, [load]);
  return <>
    <div className="library-toolbar admin-toolbar"><span className="admin-hint">Every change of roles, documents and persona sharing, newest first.</span>
      <button type="button" disabled={loading} onClick={() => void load(null)}>Refresh</button></div>
    {error && <p role="alert">{error}</p>}
    <ol className="admin-log">{log.items.map(e => <li key={e.id} className={e.action === "persona.paused" ? "admin-log-warning" : undefined}>
      <time dateTime={e.created_at}>{when(e.created_at)}</time>
      <span className="admin-log-actor">{e.actor}</span>
      <span>{e.summary}</span>
    </li>)}</ol>
    {!loading && !log.items.length && !error && <p className="admin-empty">Nothing has changed yet.</p>}
    {log.next_before && <button type="button" className="admin-more" disabled={loading} onClick={() => void load(log.next_before)}>Show older</button>}
  </>;
}

export function AdminPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("people");
  if (!isAdmin(user))
    return <main className="content-page"><p role="alert">Only admins can open this page.</p></main>;
  return <main className="content-page admin-page">
    <div className="page-intro"><h1>Admin</h1><p>Roles, who can open which documents and personas, and every change of access.</p></div>
    <div className="admin-tabs" role="tablist" aria-label="Admin sections">{TABS.map(t =>
      <button key={t.id} type="button" role="tab" id={`admin-tab-${t.id}`} aria-selected={tab === t.id} aria-controls="admin-tab-panel" onClick={() => setTab(t.id)}>{t.label}</button>)}
    </div>
    <div key={tab} id="admin-tab-panel" role="tabpanel" aria-labelledby={`admin-tab-${tab}`}>
      {tab === "people" && <People />}
      {tab === "documents" && <Documents />}
      {tab === "personas" && <Personas />}
      {tab === "log" && <AccessLog />}
    </div>
  </main>;
}
