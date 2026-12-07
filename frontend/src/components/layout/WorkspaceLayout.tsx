import { useEffect, useRef, type ReactNode } from "react";
import type { User } from "../../api/auth";
import type { PageId } from "../../routing/routes";
import { useWorkspaceState } from "../../workspace/WorkspaceState";
import { SiteFooter } from "./SiteFooter";
import { NavigationRail } from "./NavigationRail";
import { ChatSidebar } from "./ChatSidebar";
import { Icon } from "../ui/Icon";
import { BinaryBackdrop } from "../home/BinaryRibbons";
import "../../styles/workspace.css";
export function WorkspaceLayout({ page, user, onLogout, children }: {
  page: PageId;
  user: User;
  onLogout: () => void;
  children: ReactNode;
}) {
  const { sidebar, setSidebar, setPersona, setPickerQuery } = useWorkspaceState();
  const previousPage = useRef(page);
  useEffect(() => {
    if (previousPage.current === "chat" && page !== "chat") { setPersona(null); setPickerQuery(""); }
    previousPage.current = page;
  }, [page, setPersona, setPickerQuery]);
  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape")
        setSidebar(false);
    }; window.addEventListener("keydown", close); return () => window.removeEventListener("keydown", close);
  }, [setSidebar]);
  useEffect(() => {
    const media = window.matchMedia?.("(max-width: 800px)");
    const closeOnNarrow = () => { if (media?.matches) setSidebar(false); };
    media?.addEventListener("change", closeOnNarrow);
    return () => media?.removeEventListener("change", closeOnNarrow);
  }, [setSidebar]);
  const title = { home: "Home", chat: "Chat", personas: "Persona Library", analytics: "Analytics", interview: "My Knowledge", documents: "My Knowledge", admin: "Admin" }[page];
  return <div className="workspace" data-page={page}>
    <BinaryBackdrop />
    <NavigationRail page={page} user={user} onLogout={onLogout} />{page === "chat" && <ChatSidebar />}<div className="workspace-main">
      <header className="workspace-header">
        <div>{page === "chat" && <button className="sidebar-toggle" aria-label="Toggle chat sidebar" aria-expanded={sidebar} aria-controls="chat-sidebar" title={sidebar ? "Collapse chat sidebar" : "Expand chat sidebar"} onClick={() => setSidebar(!sidebar)}>
          <Icon name="menu" />
        </button>}<strong>{title}</strong>
        </div>
      </header>{children}
      <SiteFooter />
    </div>
  </div>;
}
