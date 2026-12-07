import { useState } from "react";
import { ProfileField } from "./ProfileField";
import { useAuth } from "../../auth/AuthContext";
import { isAdmin } from "../../auth/roles";

export interface RoleTopics {
  role: string;
  topics: string[];
}

// which persona the confirmed transcript is built into
export type PersonaTarget = "individual" | "role";

// What the person's employee profile says about them (GET /api/interviews/profile).
export interface InterviewProfile {
  full_name: string;
  title: string | null;
  discipline: string | null;
  office: string | null;
}

const DISCIPLINES = ["Civil", "Geotechnical", "Environmental", "Structural", "Transportation",
  "Water Resources", "Survey", "Geology", "Business Development", "Operations"] as const;

type ProfileKey = keyof InterviewProfile;
const FIELDS: { key: ProfileKey; label: string; placeholder: string; suggestions?: readonly string[] }[] = [
  { key: "full_name", label: "Name", placeholder: "Your full name" },
  { key: "title", label: "Job title", placeholder: "e.g. Senior Principal" },
  { key: "discipline", label: "Discipline", placeholder: "e.g. Geotechnical", suggestions: DISCIPLINES },
  { key: "office", label: "Office", placeholder: "e.g. Parsippany, NJ" },
];

export function InterviewSetup({ roles, busy, error, profile, onStart }: {
  roles: RoleTopics[];
  busy: boolean;
  error: string;
  // Starts as the signup name and nothing else; saved values come back here.
  profile: InterviewProfile;
  // changes: only the profile values typed or edited here, saved before the interview starts.
  onStart: (changes: Partial<InterviewProfile>, role: string, topics: string[], target: PersonaTarget) => void;
}) {
  const { user } = useAuth();
  const admin = isAdmin(user);
  const saved = (key: ProfileKey) => profile[key]?.trim() ?? "";
  // An empty value is typed straight in; a saved one waits for its pencil.
  const [editing, setEditing] = useState(() =>
    Object.fromEntries(FIELDS.map(({ key }) => [key, !saved(key)])) as Record<ProfileKey, boolean>);
  const [drafts, setDrafts] = useState(() =>
    Object.fromEntries(FIELDS.map(({ key }) => [key, saved(key)])) as Record<ProfileKey, string>);
  const current = (key: ProfileKey) => (editing[key] ? drafts[key].trim() : saved(key));
  const changes = Object.fromEntries(FIELDS.map(({ key }) => key)
    .filter(key => editing[key] && current(key) && current(key) !== saved(key))
    .map(key => [key, current(key)])) as Partial<InterviewProfile>;
  const name = current("full_name");
  const title = current("title");
  const [role, setRole] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [target, setTarget] = useState<PersonaTarget>("individual");
  const topics = roles.find(item => item.role === role)?.topics ?? [];
  const ready = !busy && selected.length > 0 && !!name && !!title;
  return <form className="interview-setup" onSubmit={event => {
    event.preventDefault();
    if (ready) onStart(changes, role, topics.filter(topic => selected.includes(topic)), admin ? target : "individual");
  }}>
    <h2>{name && title ? `${name}, ${title}` : "Set up your interview"}</h2>
    {FIELDS.map(({ key, label, placeholder, suggestions }, index) => <ProfileField key={key} label={label}
      value={saved(key) || null} draft={drafts[key]} editing={editing[key]} placeholder={placeholder}
      suggestions={suggestions} disabled={busy}
      hint={index === FIELDS.length - 1 ? "Colleagues see these on your profile. Name and job title are needed to start; everything is saved when you start." : undefined}
      onChange={draft => setDrafts(previous => ({ ...previous, [key]: draft }))}
      onEdit={() => { setDrafts(previous => ({ ...previous, [key]: saved(key) })); setEditing(previous => ({ ...previous, [key]: true })); }}
      onCancel={() => { setDrafts(previous => ({ ...previous, [key]: saved(key) })); setEditing(previous => ({ ...previous, [key]: false })); }} />)}
    <label>Role
      <select value={role} disabled={busy} required onChange={event => {
        setRole(event.target.value);
        setSelected([]);
      }}>
        <option value="">Select your role</option>
        {roles.map(item => <option key={item.role}>{item.role}</option>)}
      </select>
    </label>
    {role && <fieldset disabled={busy}>
      <legend>Choose up to five topics</legend>
      {topics.map(topic => <label key={topic}>
        <input type="checkbox" checked={selected.includes(topic)} disabled={selected.length >= 5 && !selected.includes(topic)}
          onChange={event => setSelected(event.target.checked ? [...selected, topic] : selected.filter(value => value !== topic))} />
        {topic}
      </label>)}
    </fieldset>}
    {role && admin && <fieldset disabled={busy} className="persona-target">
      <legend>Which persona should this interview build?</legend>
      <label>
        <input type="radio" name="persona-target" checked={target === "individual"} onChange={() => setTarget("individual")} />
        <span><strong>My own persona</strong><small>Colleagues consult you by name.</small></span>
      </label>
      <label>
        <input type="radio" name="persona-target" checked={target === "role"} onChange={() => setTarget("role")} />
        <span><strong>The {role} persona</strong><small>Your knowledge joins everyone interviewed for this role.</small></span>
      </label>
    </fieldset>}
    {!admin && <p className="small-note">Your interviews update your one personal persona. Only admins can create additional personas or import sample portfolios.</p>}
    {!roles.length && <p role="status">No interview roles are available.</p>}
    {error && <p role="alert">{error}</p>}
    <button type="submit" className="primary" disabled={!ready}>Start interview</button>
  </form>;
}
