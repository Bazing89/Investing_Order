import { useRef, type Dispatch, type SetStateAction, type ReactNode } from "react";
import { useDictation } from "../../hooks/useDictation";
import { Icon } from "../ui/Icon";
export function PreviewComposer({ text, setText, interview = false, onSend, onStop, onAttach, attachments, attachmentError, sendBlocked = false, isStreaming = false, disabled = false }: {
  text: string;
  setText: Dispatch<SetStateAction<string>>;
  interview?: boolean;
  onSend?: (text: string) => void;
  onStop?: () => void;
  onAttach?: () => void;
  attachments?: ReactNode;
  attachmentError?: string | null;
  sendBlocked?: boolean;
  isStreaming?: boolean;
  disabled?: boolean;
}) {
  const { toggle, phase, message, supported } = useDictation(setText);
  const input = useRef<HTMLTextAreaElement>(null);
  const listening = phase === "listening" || phase === "stopping";
  const micLabel = !supported ? "Dictation unavailable" : listening ? "Stop dictation" : "Start dictation";
  const send = () => {
    if (!onSend || !text.trim() || disabled || sendBlocked || listening || isStreaming) return;
    if (interview) input.current?.focus({ preventScroll: true });
    onSend(text);
    if (!interview) setText("");
  };
  return <div className="composer-area">
    <div className="composer">
      {attachments}
      {attachmentError && <p className="attachment-error" role="alert">{attachmentError}</p>}
      <textarea ref={input} aria-label={interview ? "Interview response" : "Message"} placeholder={interview ? "Reflect on your experience…" : "Ask about projects, decisions, and lessons learned…"} value={text} disabled={!interview && disabled} readOnly={interview && disabled} onChange={e => setText(e.target.value)} onKeyDown={e => {
        if (onSend && e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
          e.preventDefault();
          send();
        }
      }} />
      <div className="composer-tools">
        <button type="button" disabled={!onAttach || disabled || isStreaming} title={interview ? "Open supporting documents" : onAttach ? "Attach documents" : "Start a chat to attach documents"} onClick={onAttach}>
          <Icon name="attach" /> Attach</button>
        <span />
        <button type="button" disabled={!supported || disabled || isStreaming || phase === "stopping"}
          aria-label={micLabel} title={micLabel} onClick={toggle}>
          <Icon name={listening ? "stop" : "mic"} />
        </button>
        {isStreaming ? <button className="send" onClick={onStop}>Stop</button> :
          <button className="send" disabled={!onSend || disabled || sendBlocked || listening || !text.trim()} onClick={send}>Send <Icon name="arrow" /></button>}
      </div>
    </div>
    {message && <small role="status">{message}</small>}
  </div>;
}
