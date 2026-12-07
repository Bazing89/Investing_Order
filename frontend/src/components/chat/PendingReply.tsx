export function PendingReply({ label = "Thinking…" }: { label?: string }) {
  return <span role="status" className="reply-pending">
    <span className="reply-dots" aria-hidden="true"><i /><i /><i /></span>
    {label}
  </span>;
}
