import { useEffect, useLayoutEffect, useRef } from "react";
import type { ChatMessage } from "../types";
import { MessageBubble } from "./chat/MessageBubble";
import { AnswerBody } from "./chat/AnswerBody";
import { PendingReply } from "./chat/PendingReply";

interface Props {
  messages: ChatMessage[];
  onRegenerate?: (index: number) => void;
  regenerating?: boolean;
  regeneratingIndex?: number | null;
  // the last reply is still arriving
  isStreaming?: boolean;
}

export function MessageList({ messages, isStreaming = false, onRegenerate, regenerating, regeneratingIndex }: Props) {
  const endRef = useRef<HTMLDivElement>(null);

  const following = useRef(true);
  const previous = useRef(messages);
  useEffect(() => {
    const track = () => {
      const bottom = endRef.current?.getBoundingClientRect().bottom;
      if (bottom !== undefined) following.current = bottom <= window.innerHeight + 100;
    };
    window.addEventListener("scroll", track, { passive: true });
    return () => window.removeEventListener("scroll", track);
  }, []);

  useLayoutEffect(() => {
    const appended = messages.length > previous.current.length;
    if (appended) following.current = true;
    if (following.current && (isStreaming || appended || previous.current === messages)) {
      endRef.current?.scrollIntoView?.({ block: "nearest", behavior: "instant" });
    }
    previous.current = messages;
  }, [messages, isStreaming]);

  return (
    <div className="message-list" aria-live="polite">
      {messages.map((message, i) => (
        <MessageBubble key={i} role={message.role} animateEntry={isStreaming && i >= messages.length - 2}
          revision={message.messageId} regenerating={regeneratingIndex === i}
          text={isStreaming && i === messages.length - 1 ? undefined : message.content}
          disabled={isStreaming || regenerating}
          onRegenerate={message.role === "assistant" && message.messageId && onRegenerate && messages[i - 1]?.role === "user"
            ? () => onRegenerate(i) : undefined} author={message.role === "user" ? "You" : "Assistant"}>
          {message.content && message.role === "assistant" ? (
            <AnswerBody content={message.content} sources={message.sources} />
          ) : message.content || (
            message.status === "error" || message.status === "cancelled"
              ? <em>{message.status === "error" ? "Reply failed." : "Reply cancelled."}</em>
              : <PendingReply label={message.searching ? `${message.searching}…` : undefined} />
          )}
        </MessageBubble>
      ))}
      <div ref={endRef} />
    </div>
  );
}
