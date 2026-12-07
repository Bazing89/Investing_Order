import { useChatAttachments } from "./useChatAttachments";
import { useCallback, useEffect, useRef, useState } from "react";
import { getChat } from "../api/chats";
import { ApiError, streamChat } from "../api/client";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";
import type { ChatMessage, ChatModel, ChatSource } from "../types";

// A saved message's sources can be partial (older rows), so keep only the ones the UI can show.
function usableSources(sources: Partial<ChatSource>[] | undefined): ChatSource[] {
  return (sources ?? []).filter(
    (s): s is ChatSource => typeof s.document_id === "number" && !!s.filename,
  );
}

// persona: ID of the persona picked for a new chat. A chat keeps the persona its first
// question used (null = all documents); the backend refuses a different one.
export function useChatStream(model?: ChatModel, persona?: number, restoreDraft?: (question: string) => void) {
  const run = useAuthenticatedOperation();
  const attachmentState = useChatAttachments();
  const { attachments, setAttachments, resetAttachments, attachmentsBlocked } = attachmentState;
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [regeneratingIndex, setRegenerating] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const loadingRef = useRef(false);
  const selectionRef = useRef(0);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  // One id for every question in this chat, so analytics counts it as one conversation.
  const conversationRef = useRef<string>(crypto.randomUUID());
  // The persona this chat is fixed to, once it has messages.
  const [chatPersona, setChatPersona] = useState<number | null>(null);
  const reopened = useRef(false);
  const draftProject = useRef<string | undefined>(undefined);
  useEffect(() => () => {
    selectionRef.current += 1;
    abortRef.current?.abort();
  }, []);

  const send = useCallback(
    async (text: string) => {
      const question = text.trim();
      if (!question || attachmentsBlocked || isStreaming || loadingRef.current || abortRef.current) return;

      const history: ChatMessage[] = [
        ...messages.filter(message => message.role !== "assistant" || message.content.trim()),
        { role: "user", content: question },
      ];
      // The empty assistant message is filled in as tokens arrive.
      const documentIds = attachments.flatMap(doc => doc.id === undefined ? [] : [doc.id]);
      setMessages([...messages, { role: "user", content: question, documentIds }, { role: "assistant", content: "" }]);
      setError(null);
      setIsStreaming(true);
      const controller = new AbortController();
      abortRef.current = controller;
      const selection = selectionRef.current;
      const isCurrent = () => selection === selectionRef.current;
      const conversationId = conversationRef.current;
      const sentPersona = messages.length || reopened.current ? chatPersona ?? undefined : persona;
      if (!messages.length && !reopened.current) setChatPersona(persona ?? null);

      const appendToReply = (token: string) =>
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          return [...prev.slice(0, -1), { ...last, content: last.content + token }];
        });
      // Status events come before any token too, while a persona chat searches.
      const showSearching = (searching: string) =>
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          if (last?.role !== "assistant") return prev;
          return [...prev.slice(0, -1), { ...last, searching }];
        });
      // The metadata event comes before the first token, so the reply is still the last message.
      const attachSources = (sources: ChatSource[], messageId: string) => {
        const shown = usableSources(sources);
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          if (last?.role !== "assistant") return prev;
          return [...prev.slice(0, -1), { ...last, ...(shown.length ? { sources: shown } : {}), messageId }];
        });
      };

      try {
        await run(token => isCurrent() && !controller.signal.aborted ? streamChat(
          token,
          history,
          (event) => {
            if (!isCurrent()) return;
            if (event.type === "token") appendToReply(event.content);
            else if (event.type === "status") showSearching(event.message);
            else if (event.type === "metadata") attachSources(event.answered ? event.sources : [], event.message_id);
            else if (event.type === "error") setError(event.message);
          },
          controller.signal,
          documentIds,
          model,
          conversationId,
          sentPersona,
          draftProject.current,
        ) : Promise.resolve());
        if (isCurrent()) draftProject.current = undefined;
      } catch (err) {
        if (isCurrent() && !controller.signal.aborted) {
          setError(err instanceof Error ? err.message : String(err));
          // Only these explicit HTTP errors are known to precede the claim. A network
          // failure or interrupted stream may already have persisted the conversation.
          const rejectedPersona = err instanceof ApiError && (
            (err.status === 404 && err.detail === "Persona not found") ||
            (err.status === 409 && err.detail === "This persona isn't published")
          );
          if (!messages.length && !reopened.current && rejectedPersona) {
            setMessages([]);
            setChatPersona(null);
            conversationRef.current = crypto.randomUUID();
            restoreDraft?.(question);
          }
        }
      } finally {
        if (isCurrent()) {
          abortRef.current = null;
          setIsStreaming(false);
          // Drop the placeholder if no reply text arrived.
          setMessages((prev) => {
            const last = prev[prev.length - 1];
            return last?.role === "assistant" && !last.content ? prev.slice(0, -1) : prev;
          });
        }
      }
    },
    [messages, isStreaming, model, persona, chatPersona, run, restoreDraft, attachments, attachmentsBlocked],
  );

  async function regenerate(index: number) {
    const original = messages[index];
    const prompt = messages[index - 1];
    if (!original?.messageId || prompt?.role !== "user" || abortRef.current || loadingRef.current) return;
    const selection = selectionRef.current;
    const controller = new AbortController();
    abortRef.current = controller;
    setRegenerating(index);
    setError(null);
    const replacement: ChatMessage = { role: "assistant", content: "" };
    let complete = false;
    try {
      const history = messages.slice(0, index).filter(message => message.role !== "assistant" || message.content.trim());
      await run(token => streamChat(token, history, event => {
        if (event.type === "metadata") {
          replacement.messageId = event.message_id;
          replacement.sources = usableSources(event.sources);
        } else if (event.type === "token") replacement.content += event.content;
        else if (event.type === "done") complete = true;
        else if (event.type === "error") throw new Error(event.message);
      }, controller.signal, prompt.documentIds, model, conversationRef.current,
      chatPersona ?? undefined, undefined, original.messageId));
      if (!complete || !replacement.content) throw new Error("The response could not be regenerated.");
      if (selection === selectionRef.current) {
        setMessages(previous => previous.map((message, i) => i === index ? replacement : message));
      }
    } catch (err) {
      if (selection === selectionRef.current) setError(String(err));
    } finally {
      if (selection === selectionRef.current) {
        abortRef.current = null;
        setRegenerating(null);
      }
    }
  }

  const stop = useCallback(() => abortRef.current?.abort(), []);

  // New chat: a fresh conversation id and an empty transcript.
  const reset = useCallback((projectId?: string) => {
    setRegenerating(null);
    draftProject.current = projectId;
    reopened.current = false;
    selectionRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    loadingRef.current = false;
    setIsLoading(false);
    setIsStreaming(false);
    conversationRef.current = crypto.randomUUID();
    setMessages([]);
    resetAttachments();
    setChatPersona(null);
    setError(null);
  }, [resetAttachments]);

  // Reopen a saved chat: load its messages, and the next question continues it.
  const openChat = useCallback(async (id: string) => {
    setRegenerating(null);
    conversationRef.current = id;
    draftProject.current = undefined;
    const selection = ++selectionRef.current;
    abortRef.current?.abort();
    abortRef.current = null;
    loadingRef.current = true;
    setIsLoading(true);
    setIsStreaming(false);
    setMessages([]);
    resetAttachments();
    setChatPersona(null);
    setError(null);
    try {
      const chat = await run(token => getChat(token, id));
      if (selection !== selectionRef.current) return;
      conversationRef.current = chat.id;
      const lastQuestion = [...chat.messages].reverse().find(message => message.role === "user");
      setAttachments((lastQuestion?.document_ids ?? []).map(id => ({ id, filename: `Document #${id}` })));
      reopened.current = true;
      setChatPersona(chat.persona_id);
      setMessages(chat.messages.map(({ role, content, status, sources, message_id, document_ids }) => {
        const shown = usableSources(sources);
        return { role, content, status, ...(message_id ? { messageId: message_id } : {}),
          ...(role === "user" && document_ids?.length ? { documentIds: document_ids } : {}),
          ...(shown.length ? { sources: shown } : {}) };
      }));
    } catch (err) {
      if (selection !== selectionRef.current) return;
      conversationRef.current = crypto.randomUUID();
      reopened.current = false;
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (selection === selectionRef.current) {
        loadingRef.current = false;
        setIsLoading(false);
      }
    }
  }, [run, resetAttachments, setAttachments]);

  const forgetProject = useCallback((id: string) => {
    if (draftProject.current === id) draftProject.current = undefined;
  }, []);

  function clearIfDeleted(id: string) {
    if (conversationRef.current !== id) return false;
    reset();
    return true;
  }

  // Locked once the chat has messages: the persona can't change until a new chat.
  const personaLocked = reopened.current || messages.length > 0;
  return { ...attachmentState, clearIfDeleted, messages, isStreaming, isLoading, error, send, regenerate, regenerating: regeneratingIndex !== null, regeneratingIndex, stop, reset, openChat, forgetProject, chatPersona, personaLocked };
}
