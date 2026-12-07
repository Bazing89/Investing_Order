import { useCallback, useEffect, useRef, useState } from "react";
import { getDocument, uploadDocuments } from "../api/documents";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";

export const CHAT_FILE_TYPES = ".pdf,.docx,.txt,.md,.html,.htm,.png,.jpg,.jpeg,.webp";
export interface ChatAttachment {
  id?: number;
  key?: string;
  filename: string;
  status?: "uploading" | "processing" | "ready" | "failed";
  error?: string;
}

export function useChatAttachments() {
  const run = useAuthenticatedOperation();
  const [attachments, setAttachments] = useState<ChatAttachment[]>([]);
  const current = useRef(attachments);
  current.current = attachments;
  const generation = useRef(0);
  const [attachmentError, setAttachmentError] = useState<string | null>(null);
  useEffect(() => () => { generation.current++; }, []);
  const resetAttachments = useCallback(() => {
    generation.current++;
    current.current = [];
    setAttachments([]);
    setAttachmentError(null);
  }, []);

  const addFiles = useCallback((files: File[]) => {
    if (!files.length) return;
    if (files.length + current.current.length > 10) {
      setAttachmentError("Attach up to 10 files per conversation.");
      return;
    }
    const invalid = files.find(file => !file.size || file.size > (/\.(png|jpe?g|webp)$/i.test(file.name) ? 20 : 25) * 1024 * 1024 || !CHAT_FILE_TYPES.split(",").includes("." + file.name.split(".").pop()?.toLowerCase()));
    if (invalid) {
      setAttachmentError(`${invalid.name}: choose a nonempty PNG, JPEG, WebP, PDF, DOCX, text, Markdown, or HTML file up to 25 MB (images up to 20 MB).`);
      return;
    }
    setAttachmentError(null);
    const items = files.map(file => ({ key: crypto.randomUUID(), filename: file.name, status: "uploading" as const }));
    current.current = [...current.current, ...items];
    setAttachments(current.current);
    const selectedGeneration = generation.current;
    for (const [index, file] of files.entries()) {
      const key = items[index].key;
      const active = () => generation.current === selectedGeneration && current.current.some(item => item.key === key);
      const update = (patch: Partial<ChatAttachment>) => {
        if (!active()) return;
        current.current = current.current.map(item => item.key === key ? { ...item, ...patch } : item);
        setAttachments(current.current);
      };
      void (async () => {
        try {
          const uploaded = await run(token => uploadDocuments(token, [file]));
          if (!active()) return;
          let document = uploaded[0];
          if (!document) throw new Error("This file is already stored; no new attachment was created.");
          update({ id: document.id, status: document.status === "ready" ? "ready" : "processing" });
          for (let attempt = 0; document.status !== "ready"; attempt++) {
            if (document.status === "failed") throw new Error(document.error || "Could not process this file.");
            if (attempt >= 150) throw new Error("Processing is taking too long. Remove this attachment and try again later.");
            await new Promise(resolve => window.setTimeout(resolve, 2000));
            if (!active()) return;
            document = await run(token => getDocument(token, document.id));
            if (!active()) return;
          }
          update({ status: "ready" });
        } catch (error) {
          update({ status: "failed", error: error instanceof Error ? error.message : String(error) });
        }
      })();
    }
  }, [run]);

  const removeAttachment = useCallback((attachment: ChatAttachment) => {
    current.current = current.current.filter(item => attachment.key ? item.key !== attachment.key : item.id !== attachment.id);
    setAttachments(current.current);
    setAttachmentError(null);
  }, []);
  const attachmentsBlocked = attachments.some(item => item.status && item.status !== "ready");
  return { attachments, setAttachments, addFiles, removeAttachment, resetAttachments, attachmentError, attachmentsBlocked };
}
