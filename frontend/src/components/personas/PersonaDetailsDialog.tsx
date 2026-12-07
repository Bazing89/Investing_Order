import { useEffect, useRef, useState } from "react";
import type { Persona, PersonaDetail, PersonaRevision } from "../../api/personas";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import { Dialog } from "../ui/Dialog";
import { Icon } from "../ui/Icon";
import { describeSharing, SharingForm } from "./SharingForm";
import { ProfilePreview } from "./ProfilePreview";
import "../../styles/persona-details.css";

function DisplayDate({ label, value }: { label: string; value?: string | null }) {
  if (!value || Number.isNaN(Date.parse(value))) return null;
  return <div><dt>{label}</dt><dd><time dateTime={value}>
    {new Date(value).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}
  </time></dd></div>;
}

export function PersonaDetailsDialog({ persona, onClose, onChoose, onChanged }: {
  persona: Persona;
  onClose: () => void;
  onChoose: (persona: Persona) => void;
  onChanged?: () => void;
}) {
  const api = useAuthenticatedApi();
  const [sharing, setSharing] = useState(false);
  const sharingSection = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (sharing) sharingSection.current?.focus();
  }, [sharing]);
  const [saved, setSaved] = useState("");
  const [profile, setProfile] = useState<string | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    setLoadError(false);
    setProfile(null);
    if (persona.published) {
      api<PersonaDetail>(`/api/personas/${persona.id}`).then(detail => {
        if (active) setProfile(detail.profile?.trim() || null);
      }).catch(() => { if (active) setLoadError(true); });
    } else if (persona.can_manage || persona.can_review) {
      api<PersonaRevision[]>(`/api/personas/${persona.id}/revisions`).then(revisions => {
        if (active) setProfile(revisions[0]?.profile?.trim() || null);
      }).catch(() => { if (active) setLoadError(true); });
    }
    return () => { active = false; };
  }, [api, persona.id, persona.published, persona.can_manage, persona.can_review, persona.updated_at, persona.paused, attempt]);

  const publishing = !persona.published && persona.can_review;
  const available = persona.published && !persona.paused;
  const type = persona.kind === "individual" ? "Individual" : "Team";
  const progress = persona.source_count ? Math.min(100, 100 * persona.indexed_count / persona.source_count) : 0;
  return <Dialog label="Persona details" closeLabel="Close persona details" onClose={onClose}>
    <header className="library-detail-header">
      <div className="library-detail-kind"><span className="persona-tile"><Icon name={persona.kind === "individual" ? "person" : "people"} /></span>{type} persona</div>
      <h2>{persona.name}</h2>
      <span className="library-detail-status" data-available={available}>{persona.paused ? "Paused" : persona.published ? "Published" : "Draft"}</span>
    </header>
    <div className="library-detail-body">
      {persona.description && <section><h3>Overview</h3><p>{persona.description}</p></section>}
      <section className="library-detail-knowledge"><h3>Knowledge sources</h3>
        <p><strong>{persona.indexed_count}</strong> of {persona.source_count} sources indexed</p>
        <div className="library-detail-meter" aria-hidden="true"><span style={{ width: progress + "%" }} /></div>
        <p className="library-detail-note">Access to source files is managed separately.</p>
      </section>
      {profile && <ProfilePreview label={persona.published ? "Published profile" : "Draft profile"} profile={profile} />}
      {loadError && <p role="status">Couldn’t load the profile. <button type="button" className="document-text-action" onClick={() => setAttempt(n => n + 1)}>Retry</button></p>}
      {persona.contributors.length > 0 && <section><h3>Contributors <span className="library-detail-count">{persona.contributors.length}</span></h3>
        <ul className="library-contributors">{persona.contributors.map(c => <li key={c.id}>
          <span className="library-person-icon" aria-hidden="true"><Icon name="person" /></span>
          <div><strong>{c.full_name}</strong>{(c.title || c.discipline) && <small>{[c.title, c.discipline].filter(Boolean).join(" · ")}</small>}</div>
        </li>)}</ul>
      </section>}
      {(persona.published_at || persona.updated_at) && <dl className="library-detail-dates">
        <DisplayDate label="Published" value={persona.published_at} /><DisplayDate label="Last updated" value={persona.updated_at} />
      </dl>}
      {saved && <p role="status">Now available to {saved}.</p>}
      {sharing && persona.can_share && <div ref={sharingSection} tabIndex={-1} role="region" aria-label="Sharing settings"><SharingForm personaId={persona.id} mode={publishing ? "publish" : "update"} onSaved={result => {
        setSaved(describeSharing(result));
        setSharing(false);
        onChanged?.();
      }} /></div>}
    </div>
    <footer className="library-detail-footer">
      {!available && <p>{persona.paused ? "Chat is paused until source access is restored." : "Publish this persona to open it in chat."}</p>}
      <div>{persona.can_share && <button type="button" aria-expanded={sharing} onClick={() => setSharing(value => !value)}>
        {sharing ? "Close sharing" : publishing ? "Make available" : "Manage sharing"}</button>}
        <button className="primary" disabled={!available} onClick={() => onChoose(persona)}>Open in Chat <Icon name="arrow" /></button>
      </div>
    </footer>
  </Dialog>;
}
