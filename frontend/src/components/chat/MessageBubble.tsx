import { useRef, useState, type ReactNode } from "react";
import type { ChatMessage } from "../../types";

import { Icon } from "../ui/Icon";

interface Props {
  animateEntry?: boolean;
  revision?: string;
  regenerating?: boolean;
  text?: string;
  onRegenerate?: () => void;
  disabled?: boolean;
  role: ChatMessage["role"];
  author: string;
  children: ReactNode;
}

export function MessageBubble({ role, author, children, text, onRegenerate, disabled, animateEntry, revision, regenerating }: Props) {
  // Pin the entrance to the message's first render. Streaming tokens and history loads
  // should never restart it. A successful replacement gets its own body element.
  const entered = useRef(animateEntry);
  const firstRevision = useRef(revision);
  if (!firstRevision.current && revision) firstRevision.current = revision;
  const [copyFailed, setCopyFailed] = useState(false);
  async function copy() {
    if (!text) return;
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(text);
      else {
        const field = document.createElement("textarea");
        field.value = text;
        field.style.cssText = "position:fixed;opacity:0;pointer-events:none";
        const focused = document.activeElement;
        document.body.append(field);
        try {
          field.select();
          if (!document.execCommand("copy")) throw new Error("Copy unavailable");
        } finally {
          field.remove();
          if (focused instanceof HTMLElement) focused.focus({ preventScroll: true });
        }
      }
      setCopyFailed(false);
    } catch { setCopyFailed(true); }
  }
  return <><div className={`message message--${role}${entered.current ? " motion-enter" : ""}`}>
    <span className="message__author">{author}</span>
    <div key={revision} className={`message__body${revision && revision !== firstRevision.current ? " motion-fade" : ""}`}>{children}</div>
  </div>
    {(text || onRegenerate) && <div className={`message-actions message-actions--${role}`}>
      {text && <button type="button" aria-label="Copy message" onClick={copy}
        aria-invalid={copyFailed || undefined}><Icon name="copy" /></button>}
      {onRegenerate && <button type="button" aria-label="Regenerate response" aria-busy={!!regenerating} disabled={disabled} onClick={onRegenerate}><Icon name="refresh" /></button>}
    </div>}
  </>;
}
