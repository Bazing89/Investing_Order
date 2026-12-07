import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { listChats, type ChatSummary } from "../../api/chats";
import { useAuthenticatedOperation } from "../../auth/useAuthenticatedApi";
import { Icon } from "../ui/Icon";

export function ChatSearch({ onOpen, visible }: { onOpen: (id: string) => void; visible: boolean }) {
  const run = useAuthenticatedOperation();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const anchor = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const generation = useRef(0);
  const fetching = useRef(false);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<ChatSummary[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const shown = visible && open && !!query.trim();

  useEffect(() => {
    const version = ++generation.current;
    fetching.current = false;
    if (!shown) return;
    setItems([]); setCursor(null); setError(""); setLoading(true);
    const timer = window.setTimeout(() => {
      fetching.current = true;
      void run(token => listChats(token, null, 20, undefined, query)).then(result => {
        if (generation.current !== version) return;
        setItems(result.items); setCursor(result.next_cursor);
      }).catch(err => {
        if (generation.current === version) setError(String(err));
      }).finally(() => {
        if (generation.current === version) { fetching.current = false; setLoading(false); }
      });
    }, 250);
    return () => { window.clearTimeout(timer); generation.current++; };
  }, [query, shown, attempt, run]);

  useLayoutEffect(() => {
    if (!shown || !anchor.current || !panel.current) return;
    const position = () => {
      const box = anchor.current!.getBoundingClientRect();
      const menu = panel.current!;
      const width = Math.min(Math.max(box.width, 300), window.innerWidth - 16);
      menu.style.width = `${width}px`;
      menu.style.left = `${Math.max(8, Math.min(box.left, window.innerWidth - width - 8))}px`;
      const below = window.innerHeight - box.bottom - 14;
      const above = below < 160 && box.top > below;
      menu.style.top = above ? "auto" : `${Math.max(8, box.bottom + 6)}px`;
      menu.style.bottom = above ? `${window.innerHeight - box.top + 6}px` : "auto";
      menu.style.maxHeight = `${Math.max(40, Math.min(400, above ? box.top - 14 : below))}px`;
    };
    position();
    window.addEventListener("resize", position);
    const outside = (event: PointerEvent) => {
      if (!anchor.current?.contains(event.target as Node) && !panel.current?.contains(event.target as Node)) setOpen(false);
    };
    const close = () => setOpen(false);
    window.addEventListener("pointerdown", outside);
    window.addEventListener("hashchange", close);
    return () => { window.removeEventListener("resize", position); window.removeEventListener("pointerdown", outside); window.removeEventListener("hashchange", close); };
  }, [shown]);

  async function more() {
    if (!cursor || fetching.current) return;
    const version = generation.current;
    fetching.current = true; setLoading(true); setError("");
    try {
      const result = await run(token => listChats(token, cursor, 20, undefined, query));
      if (generation.current !== version) return;
      setItems(previous => [...new Map([...previous, ...result.items].map(item => [item.id, item])).values()]);
      setCursor(result.next_cursor);
    } catch (err) { if (generation.current === version) setError(String(err)); }
    finally { if (generation.current === version) { fetching.current = false; setLoading(false); } }
  }

  function keys(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.preventDefault(); event.stopPropagation(); setOpen(false); input.current?.focus();
    } else if (event.key === "Enter" && event.target === input.current) {
      event.preventDefault();
      panel.current?.querySelector<HTMLButtonElement>("button:not(:disabled)")?.click();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const buttons = Array.from(panel.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") ?? []);
      if (!buttons.length) return;
      event.preventDefault();
      const current = buttons.indexOf(document.activeElement as HTMLButtonElement);
      const next = current < 0 ? (event.key === "ArrowDown" ? 0 : buttons.length - 1) : (current + (event.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length;
      buttons[next]?.focus();
    }
  }

  return <>
    <div className="sidebar-search" ref={anchor} onKeyDown={keys}
      onBlur={event => { if (!panel.current?.contains(event.relatedTarget as Node) && !anchor.current?.contains(event.relatedTarget as Node)) setOpen(false); }}>
      <Icon name="search" />
      <input ref={input} type="search" aria-label="Search chats" placeholder="Search chats" maxLength={200}
        aria-expanded={shown} aria-controls={shown ? id : undefined} value={query}
        onFocus={event => { if (!panel.current?.contains(event.relatedTarget as Node)) setOpen(true); }}
        onClick={() => setOpen(true)} onChange={event => { setQuery(event.target.value); setOpen(true); }} />
    </div>
    {shown && createPortal(<div ref={panel} id={id} role="region" className="sidebar-action-popover chat-search-results" aria-label="Chat search results" onKeyDown={keys}
      onBlur={event => { if (!panel.current?.contains(event.relatedTarget as Node) && !anchor.current?.contains(event.relatedTarget as Node)) setOpen(false); }}>
      {items.map(item => <button key={item.id} type="button" onClick={() => { setOpen(false); onOpen(item.id); }}>
        <Icon name="chat" /><span><strong>{item.title}</strong><small>{new Date(item.updated_at).toLocaleDateString()}</small></span>
      </button>)}
      {loading && <p role="status">Searching chats…</p>}
      {error && <p role="alert">Could not search chats. <button onClick={() => cursor ? void more() : setAttempt(n => n + 1)}>Retry</button></p>}
      {!loading && !error && !items.length && <p role="status">No matching chats.</p>}
      {cursor && !error && <button disabled={loading} onClick={() => void more()}>Load more</button>}
    </div>, document.body)}
  </>;
}
