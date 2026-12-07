import type { Persona } from "../api/personas";
import { CHAT_FILE_TYPES } from "../hooks/useChatAttachments";
import "../styles/chat-attachments.css";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ChatAttachments } from "../components/chat/ChatAttachments";
import { useWorkspaceState } from "../workspace/WorkspaceState";
import { PersonaPicker } from "../components/personas/PersonaPicker";
import { PreviewComposer } from "../components/chat/PreviewComposer";
import { MessageList } from "../components/MessageList";
import { StarterQuestions } from "../components/chat/StarterQuestions";
import { useChatSession } from "../workspace/ChatSession";

// the header shrinks once you've scrolled this far down, and opens again at the very top. the gap
// between the two is wider than the height it loses, so the page shifting as it shrinks (Chrome
// keeps the text in place by scrolling) can't land back at the top and flicker it open again
export const SHRINK_AT = 240;
const OPEN_AT = 2;

// the empty chat: a published persona's name, description and starter questions, or a prompt to
// pick one
function Welcome({ persona, onAsk }: { persona: Persona | null; onAsk: (question: string) => void }) {
  if (!persona) {
    return <div className="chat-welcome">
      <h1>Whose experience can help?</h1>
      <p>Choose a persona.</p>
      <a className="library-link" href="#/personas">Explore the Persona Library <span>↗</span>
      </a>
    </div>;
  }
  // a team, or anything built from several people, is labelled as pooled knowledge; its name is
  // shown as it is, since a role name ("Regional Operations Director") isn't a team name
  const people = persona.contributors.length;
  const group = persona.kind === "team" || people > 1;
  return <div className="chat-welcome">
    {group && <p className="eyebrow">Shared knowledge{people > 1 ? ` · ${people} people` : ""}</p>}
    <h1>Ask {persona.name}</h1>
    {persona.description && <p>{persona.description}</p>}
    <StarterQuestions persona={persona} onAsk={onAsk} />
  </div>;
}

export function ChatPage() {
  const { text, setText, draftSession, persona } = useWorkspaceState();
  const chat = useChatSession();
  // starter questions only for a persona colleagues can chat with: published, and not paused
  // (a paused one can't answer, so a starter question would only end in an error)
  const starter = persona?.published && !persona.paused ? persona : null;
  const fileInput = useRef<HTMLInputElement>(null);
  const transcript = useRef<HTMLDivElement>(null);
  // the header (the "Chat" bar and the persona row) stays at the top while you scroll, shrunk to
  // a slim line while you read further down
  const [minimized, setMinimized] = useState(false);
  const hasChat = !!chat && (chat.messages.length > 0 || chat.isLoading);

  // the persona row sticks just under the "Chat" bar, and minimized it moves up into that bar,
  // right after the title. both change with the screen size and the sidebar, so they're measured
  // rather than written into the CSS
  useLayoutEffect(() => {
    const header = document.querySelector<HTMLElement>(".workspace-header");
    const page = transcript.current?.closest<HTMLElement>(".consult-page") ?? document.querySelector<HTMLElement>(".consult-page");
    if (!header || !page) return;
    const measure = () => {
      page.style.setProperty("--chat-header-height", `${header.offsetHeight}px`);
      const title = header.firstElementChild?.getBoundingClientRect();
      const row = page.querySelector(".chat-top")?.getBoundingClientRect();
      if (title && row) page.style.setProperty("--chat-title-end", `${Math.round(title.right - row.left)}px`);
    };
    measure();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    observer?.observe(header);
    return () => observer?.disconnect();
  }, [hasChat]);

  useEffect(() => {
    const follow = () => setMinimized(shrunk =>
      window.scrollY > SHRINK_AT ? true : window.scrollY <= OPEN_AT ? false : shrunk);
    window.addEventListener("scroll", follow, { passive: true });
    return () => window.removeEventListener("scroll", follow);
  }, []);

  // nothing to scroll on an empty chat, so it always shows in full
  const shrunk = minimized && hasChat;
  return <main className="consult-page">
    <div className={`chat-top${shrunk ? " is-minimized" : ""}`}>
      <PersonaPicker />
    </div>
    {hasChat ? <div className="chat-transcript" ref={transcript}>
      {chat.isLoading ? <p role="status">Loading conversation…</p> : <MessageList onRegenerate={chat.regenerate} regenerating={chat.regenerating} regeneratingIndex={chat.regeneratingIndex} messages={chat.messages} isStreaming={chat.isStreaming} />}
    </div> : <Welcome key={starter?.id ?? "empty"} persona={starter} onAsk={question => { void chat?.send(question); }} />}
    {chat?.error && <p className="chat-error" role="alert">{chat.error}</p>}
    <input ref={fileInput} type="file" multiple hidden accept={CHAT_FILE_TYPES} aria-label="Attach files"
      disabled={!chat || chat.isStreaming || chat.isLoading}
      onChange={event => { chat?.addFiles(Array.from(event.target.files ?? [])); event.target.value = ""; }} />
    <PreviewComposer onAttach={chat ? () => fileInput.current?.click() : undefined}
      attachments={chat && <ChatAttachments attachments={chat.attachments} onRemove={chat.removeAttachment} disabled={chat.isStreaming || chat.isLoading} />}
      attachmentError={chat?.attachmentError} sendBlocked={chat?.attachmentsBlocked}
      key={draftSession} text={text} setText={setText} onSend={chat?.send} onStop={chat?.stop} isStreaming={chat?.isStreaming} disabled={chat?.isLoading || chat?.regenerating} />
  </main>;
}
