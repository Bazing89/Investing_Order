import ballLogo from "../../assets/langanballlogo.jpg";
import { useWorkspaceState } from "../../workspace/WorkspaceState";
import type { PageId } from "../../routing/routes";
import type { User } from "../../api/auth";
import { isAdmin } from "../../auth/roles";
import { Icon, type IconName } from "../ui/Icon";
import { AccountMenu } from "./AccountMenu";
const items: {
  id: PageId;
  label: string;
  icon: IconName;
}[] = [{ id: "chat", label: "Chat", icon: "chat" }, { id: "personas", label: "Persona Library", icon: "library" }, { id: "interview", label: "My Knowledge", icon: "knowledge" }, { id: "analytics", label: "Analytics", icon: "chart" }];
// only admins get the admin page; the backend refuses everyone else anyway
const adminItem = { id: "admin", label: "Admin", icon: "shield" } as const;
export function NavigationRail({ page, user, onLogout }: {
  page: PageId;
  user: User;
  onLogout: () => void;
}) {
  const { setPersona, setPickerQuery } = useWorkspaceState();
  const links = isAdmin(user) ? [...items, adminItem] : items;
  return <nav className="rail" aria-label="Main navigation">
    <div className="rail-home"><a href="#/home" aria-label="Akasha home" title="Home" aria-current={page === "home" ? "page" : undefined} onClick={() => { setPersona(null); setPickerQuery(""); }}><img src={ballLogo} alt="" /></a></div>
    <div className="rail-links">{links.map(n => <a key={n.id} href={`#/${n.id}`} title={n.label} aria-label={n.label} aria-current={page === n.id || (n.id === "interview" && page === "documents") ? "page" : undefined}>
      <Icon name={n.icon} />
      <span>{n.label}</span>
    </a>)}</div>
    <AccountMenu user={user} onLogout={onLogout} />
  </nav>;
}
