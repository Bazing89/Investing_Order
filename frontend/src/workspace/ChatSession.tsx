import { createContext, useCallback, useContext, type ReactNode } from "react";
import { useChatStream } from "../hooks/useChatStream";
import { useWorkspaceState } from "./WorkspaceState";

const ChatSession = createContext<ReturnType<typeof useChatStream> | null>(null);

export function ChatSessionProvider({ children }: { children: ReactNode }) {
  const { persona, setText } = useWorkspaceState();
  const restoreDraft = useCallback((question: string) => {
    setText(current => current ? question + "\n\n" + current : question);
  }, [setText]);
  const chat = useChatStream(undefined, persona?.id, restoreDraft);
  return <ChatSession.Provider value={chat}>{children}</ChatSession.Provider>;
}

export const useChatSession = () => useContext(ChatSession);
