import { useEffect, useRef } from "react";

const icon = { "aria-hidden": true, width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
  strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

const PencilIcon = () => <svg {...icon}><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" /></svg>;
const CloseIcon = () => <svg {...icon}><path d="M18 6 6 18M6 6l12 12" /></svg>;

// One profile value, drawn like the setup form's dropdowns: a label over a single box. An
// empty value is typed straight in; a saved one is read-only and only the pencil inside the
// box (where a dropdown has its chevron) opens it. Nothing is saved here: the setup form
// saves every typed value when the interview starts.
export function ProfileField({ label, value, draft, editing, placeholder, hint, suggestions, disabled, onChange, onEdit, onCancel }: {
  label: string;
  // What the profile has saved, null when nothing yet.
  value: string | null;
  draft: string;
  editing: boolean;
  placeholder?: string;
  hint?: string;
  // Offered while typing; any other text is still accepted.
  suggestions?: readonly string[];
  disabled: boolean;
  onChange: (draft: string) => void;
  onEdit: () => void;
  onCancel: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const id = "profile-" + label.toLowerCase().replace(/\W+/g, "-");
  const name = label.toLowerCase();

  // Set by the pencil only, so a box that opens empty on load doesn't steal focus.
  const focusOnEdit = useRef(false);
  useEffect(() => {
    if (editing && focusOnEdit.current) {
      focusOnEdit.current = false;
      input.current?.focus();
      input.current?.select();
    }
  }, [editing]);

  return <div className="profile-field">
    <label htmlFor={id}>{label}</label>
    <div className="profile-control" data-editing={editing || undefined}>
      <input id={id} ref={input} value={editing ? draft : value ?? ""} readOnly={!editing} placeholder={placeholder}
        maxLength={200} disabled={disabled} aria-describedby={hint ? id + "-hint" : undefined}
        list={editing && suggestions ? id + "-options" : undefined}
        onChange={event => onChange(event.target.value)}
        onKeyDown={event => { if (event.key === "Escape" && editing && value) { event.preventDefault(); onCancel(); } }} />
      {suggestions && <datalist id={id + "-options"}>{suggestions.map(item => <option key={item} value={item} />)}</datalist>}
      <span className="profile-actions">
        {!editing ? <button type="button" aria-label={`Edit ${name}`} title={`Edit ${name}`} disabled={disabled}
          onClick={() => { focusOnEdit.current = true; onEdit(); }}><PencilIcon /></button>
          : value && <button type="button" aria-label={`Cancel editing ${name}`} title="Cancel" disabled={disabled}
            onClick={onCancel}><CloseIcon /></button>}
      </span>
    </div>
    {hint && <small id={id + "-hint"} className="profile-hint">{hint}</small>}
  </div>;
}
