import { ThemeSelect } from "../../theme/ThemeProvider";
import { useRef, useState } from "react";
import type { User } from "../../api/auth";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import { useDismissable } from "../../hooks/useDismissable";
import { Dialog } from "../ui/Dialog";

// "I'm leaving the company": closes the account and signs out. what they uploaded and made stays
function LeaveDialog({ onClose, onLeft }: { onClose: () => void; onLeft: () => void }) {
  const api = useAuthenticatedApi();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function leave() {
    setBusy(true);
    setError("");
    try {
      await api("/api/users/me/leave", { method: "POST" });
      onLeft();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }
  return <Dialog centered label="Leave the company?" closeLabel="Close confirmation" onClose={() => { if (!busy) onClose(); }}>
    <h2>Leave the company?</h2>
    <p>Your account will be closed and you'll be signed out. You can't sign in again unless an admin reopens it.</p>
    <p>Your documents, personas and chats stay under your name, so colleagues keep what you shared.</p>
    {error && <p role="alert">{error}</p>}
    <div className="confirmation-actions">
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
      <button type="button" className="confirm-delete" disabled={busy} onClick={() => void leave()}>{busy ? "Closing…" : "Close my account"}</button>
    </div>
  </Dialog>;
}

export function AccountMenu({ user, onLogout }: {
  user: User;
  onLogout: () => void;
}) {
  const [account, setAccount] = useState(false);
  const [archived, setArchived] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);
  useDismissable(account, () => setAccount(false), accountRef);
  return <>
    <div className="account-anchor" ref={accountRef}>
      <button className="avatar" aria-label="Account menu" aria-expanded={account} onClick={() => setAccount(!account)}>{(user.name || user.email).split(/\s+/).map(s => s[0]).slice(0, 2).join("").toUpperCase()}</button>{account && <div className="account-popover">
        <strong>{user.name || user.email}</strong>
        <small>{user.email}</small>
        <span className="eyebrow">{user.role || "User"} access</span>
        <hr />
        <button onClick={() => { setArchived(true); setAccount(false); }}>Archived chats</button>
        <ThemeSelect />
        <hr />
        <button onClick={onLogout}>Log out</button>
        <button className="account-leave" onClick={() => { setLeaving(true); setAccount(false); }}>Leave the company</button>
      </div>}</div>{archived && <Dialog label="Archived chats" closeLabel="Close archived chats" onClose={() => setArchived(false)}>
        <h2>Archived chats</h2>
        <p>No archived conversations.</p>
      </Dialog>}
    {leaving && <LeaveDialog onClose={() => setLeaving(false)} onLeft={onLogout} />}</>;
}
