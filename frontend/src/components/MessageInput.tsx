import { useState, type FormEvent, type KeyboardEvent } from "react";

interface Props {
  isStreaming: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  disabled?: boolean;
  label?: string;
  placeholder?: string;
}

export function MessageInput({ isStreaming, onSend, onStop, disabled = false, label = "Your question", placeholder = "Ask about past projects, methods or decisions…" }: Props) {
  const [text, setText] = useState("");

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!text.trim() || isStreaming || disabled) return;
    onSend(text);
    setText("");
  };

  // Enter sends; Shift+Enter inserts a new line.
  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <form className="message-input" onSubmit={submit}>
      <textarea
        aria-label={label}
        placeholder={placeholder}
        disabled={disabled}
        rows={2}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
      />
      {isStreaming ? (
        <button type="button" onClick={onStop} disabled={disabled}>
          Stop
        </button>
      ) : (
        <button type="submit" disabled={disabled || !text.trim()}>
          Send
        </button>
      )}
    </form>
  );
}
