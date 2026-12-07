import { useLayoutEffect, useRef } from "react";
import wordmark from "../../assets/langan-logo.png";
import { useWorkspaceState } from "../../workspace/WorkspaceState";
import { Icon } from "../ui/Icon";
import { useChatSession } from "../../workspace/ChatSession";
import { SidebarProjects } from "./SidebarProjects";
import { ChatSearch } from "./ChatSearch";
import { navigate } from "../../routing/routes";

export function ChatSidebar() {
  const { sidebar, setSidebar, setText, setPersona, setDraftSession } = useWorkspaceState();
  const chat = useChatSession();
  const panel = useRef<HTMLElement>(null);
  const grip = useRef<HTMLDivElement>(null);
  const drag = useRef<{ id: number; offset: number } | null>(null);

  function resize(width: number) {
    const element = panel.current;
    if (!element) return;
    const maximum = Math.min(480, window.innerWidth - element.getBoundingClientRect().left - 16);
    element.style.width = Math.min(maximum, Math.max(200, width)) + "px";
  }

  useLayoutEffect(() => {
    const element = panel.current;
    if (!element) return;
    if (!sidebar) {
      element.style.removeProperty("width");
      delete element.dataset.resizing;
      drag.current = null;
      return;
    }
    function updateValue() {
      if (element) grip.current?.setAttribute("aria-valuenow", String(Math.round(element.getBoundingClientRect().width)));
    }
    updateValue();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(updateValue);
    observer.observe(element);
    return () => observer.disconnect();
  }, [sidebar]);
  function newChat(projectId?: string) {
    setDraftSession(n => n + 1);
    chat?.reset(projectId);
    setText("");
    setPersona(null);
  }
  return <aside ref={panel} id="chat-sidebar" className={`chat-sidebar ${sidebar ? "is-open" : "is-collapsed"}`} inert={!sidebar} aria-hidden={!sidebar} aria-label="Chat sidebar">
    <div className="sidebar-brand">
      <img className="langan-wordmark" src={wordmark} alt="Langan" />
      <button className="sidebar-close" aria-label="Close chat sidebar" onClick={() => setSidebar(false)}><Icon name="close" /></button>
    </div>
    <button className="new-chat" onClick={() => newChat()}>
      <Icon name="plus" /> New chat</button>
    <ChatSearch visible={sidebar} onOpen={id => {
      setDraftSession(n => n + 1);
      setText("");
      void chat?.openChat(id);
      navigate("chat");
    }} />
    {chat && <SidebarProjects onNewChat={newChat} />}
    <div ref={grip} className="sidebar-resizer" role="separator" aria-label="Resize chat sidebar"
      aria-controls="chat-sidebar" aria-orientation="vertical" aria-valuemin={200} aria-valuemax={480}
      tabIndex={sidebar ? 0 : -1} title="Drag to resize, or use the left and right arrow keys"
      onPointerDown={event => {
        if (event.button !== 0 || !event.isPrimary || !panel.current) return;
        const bounds = panel.current.getBoundingClientRect();
        drag.current = { id: event.pointerId, offset: bounds.width - event.clientX };
        panel.current.dataset.resizing = "true";
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={event => {
        if (drag.current?.id === event.pointerId) resize(event.clientX + drag.current.offset);
      }}
      onLostPointerCapture={() => {
        drag.current = null;
        if (panel.current) delete panel.current.dataset.resizing;
      }}
      onKeyDown={event => {
        if (!panel.current || (event.key !== "ArrowLeft" && event.key !== "ArrowRight")) return;
        event.preventDefault();
        resize(panel.current.getBoundingClientRect().width + (event.key === "ArrowRight" ? 16 : -16));
      }} />
  </aside>;
}
