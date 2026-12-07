import { Icon, type IconName } from "../ui/Icon";
import type { ChatPersona } from "../../api/chats";

/** Which icon says who a chat is with: one person, a team, or the documents icon for chats with
 * all documents. None for a persona you can't see any more (its kind isn't sent). */
export function personaIcon(personaId: number | null, kind: ChatPersona["kind"]): IconName | null {
  if (personaId === null) return "library";
  return kind === "team" ? "people" : kind === "individual" ? "person" : null;
}

export function PersonaIcon({ personaId, kind }: { personaId: number | null; kind: ChatPersona["kind"] }) {
  const name = personaIcon(personaId, kind);
  return name && <span className={`persona-icon persona-icon--${name}`} aria-hidden="true"><Icon name={name} /></span>;
}
