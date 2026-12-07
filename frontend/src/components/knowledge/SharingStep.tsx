import { useEffect, useState } from "react";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import type { PersonaDetail, PersonaRevision, Sharing } from "../../api/personas";
import { navigate } from "../../routing/routes";
import { useInterview } from "../../workspace/InterviewState";
import { useWorkspaceState } from "../../workspace/WorkspaceState";
import { describeSharing, SharingForm } from "../personas/SharingForm";
import { PersonaBuildStatus } from "./PersonaBuildStatus";
import { ProfilePreview } from "../personas/ProfilePreview";

// the persona this interview was built into, and the version that goes live when it's made
// available (the open draft, or the newest one)
function usePersona(personaId: number | null, refresh: number) {
  const api = useAuthenticatedApi();
  const [persona, setPersona] = useState<PersonaDetail>();
  const [revision, setRevision] = useState<PersonaRevision>();
  const [error, setError] = useState("");
  useEffect(() => {
    if (personaId === null) return;
    let active = true;
    Promise.all([
      api<PersonaDetail>(`/api/personas/${personaId}`),
      api<PersonaRevision[]>(`/api/personas/${personaId}/revisions`).catch(() => []),
    ]).then(([detail, revisions]) => {
      if (!active) return;
      setPersona(detail);
      setRevision(revisions[0]);
      setError("");
    }).catch(err => { if (active) setError(String(err)); });
    return () => { active = false; };
  }, [api, personaId, refresh]);
  return { persona, revision, error };
}

export function SharingStep() {
  const { record, error: loadError, reload } = useInterview();
  const { setPersona, setPickerQuery } = useWorkspaceState();
  const [refresh, setRefresh] = useState(0);
  const [shared, setShared] = useState<{ sharing: Sharing; persona: PersonaDetail }>();
  const drafted = record?.persona_status === "drafted" ? record.persona_id : null;
  const { persona, revision, error } = usePersona(drafted, refresh);

  function home() {
    setPersona(null);
    setPickerQuery("");
    navigate("home");
  }
  function openInChat(target: PersonaDetail) {
    setPersona(target);
    setPickerQuery("");
    navigate("chat");
  }

  const body = (() => {
    if (record === undefined) return loadError ? <p role="alert">{loadError} <button onClick={() => void reload()}>Retry</button></p>
      : <p role="status">Loading interview…</p>;
    if (!record?.confirmed_at) return <>
      <p>Confirm your transcript in Review first. Your persona is built from it.</p>
      <button className="primary" onClick={() => navigate({ id: "interview", step: "review", interviewId: record?.interview_id })}>Continue to review</button>
    </>;
    if (drafted === null) return <PersonaBuildStatus record={record} />;
    if (error) return <p role="alert">{error} <button onClick={() => setRefresh(value => value + 1)}>Retry</button></p>;
    if (!persona) return <p role="status">Loading your persona…</p>;
    if (shared) return <div className="sharing-done" role="status">
      <p className="eyebrow">Available</p>
      <h3>{shared.persona.name} is available to {describeSharing(shared.sharing)}.</h3>
      <p>Colleagues with access can find it in the persona library and open it in chat.</p>
      <div className="card-actions">
        <button onClick={() => openInChat(shared.persona)}>Open in chat</button>
        <button onClick={() => navigate("personas")}>View in persona library</button>
        <button onClick={() => setShared(undefined)}>Change sharing</button>
      </div>
    </div>;
    return <>
      <div className="sharing-persona">
        <p className="eyebrow">{persona.kind === "individual" ? "Individual persona" : "Role persona"} · {persona.published ? "Published" : "Not published yet"}</p>
        <h3>{persona.name}</h3>
        {persona.description && <p>{persona.description}</p>}
        {revision && <ProfilePreview
          label={revision.status === "draft" ? "Preview the profile that will go live" : "Preview the profile colleagues see"}
          profile={revision.profile}
        />}
      </div>
      {persona.can_share
        ? <SharingForm key={persona.id} personaId={persona.id} mode="publish" onSaved={(sharing, updated) => {
          setShared({ sharing, persona: updated ?? persona });
          setRefresh(value => value + 1);
        }} />
        : <p role="status">Only its owner, the people it's built from and admins can share this persona.</p>}
    </>;
  })();

  return <section className="sharing-preview">
    <h2>Choose who can consult this knowledge</h2>
    <p>Availability is separate from access to supporting source files.</p>
    {body}
    <div className="interview-continuation">
      <button className={shared ? "primary" : undefined} onClick={home}>Return home</button>
    </div>
  </section>;
}
