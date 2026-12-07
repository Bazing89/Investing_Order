import type { ChatAttachment } from "../../hooks/useChatAttachments";
import { Icon } from "../ui/Icon";

export function ChatAttachments({ attachments, onRemove, disabled = false }: {
  attachments: ChatAttachment[];
  onRemove: (attachment: ChatAttachment) => void;
  disabled?: boolean;
}) {
  if (!attachments.length) return null;
  return <ul className="chat-attachments" aria-label="Attached documents">
    {attachments.map(attachment => <li key={attachment.key ?? attachment.id} className={attachment.status === "failed" ? "chat-attachment chat-attachment--failed" : "chat-attachment"}>
      <div className="chat-attachment-icon"><Icon name="knowledge" /></div>
      <div className="chat-attachment-copy">
        <span className="chat-attachment-name" title={attachment.filename}>{attachment.filename}</span>
        <span className="chat-attachment-status" role={attachment.status && attachment.status !== "ready" ? "status" : undefined}>
          {attachment.status === "failed" ? attachment.error : attachment.status === "uploading" ? "Uploading…" : attachment.status === "processing" ? "Processing…" : attachment.filename.split(".").pop()?.toUpperCase() + " · Ready"}
        </span>
      </div>
      <button type="button" aria-label={`Remove ${attachment.filename}`} disabled={disabled} onClick={() => onRemove(attachment)}><Icon name="close" /></button>
    </li>)}
  </ul>;
}
