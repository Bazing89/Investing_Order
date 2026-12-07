import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "./Icon";
export function Dialog({ label, closeLabel, onClose, children, centered = false, wide = false }: {
  centered?: boolean;
  wide?: boolean;
  label: string;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const container = useRef<HTMLElement>(null);
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; }, [onClose]);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const dialog = container.current;
    const initial = dialog?.querySelector<HTMLElement>("[data-dialog-focus]") ?? dialog?.querySelector("button");
    initial?.focus();
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        close.current();
        return;
      }
      if (event.key !== "Tab" || !dialog)
        return;
      const items = dialog.querySelectorAll<HTMLElement>('button:not(:disabled),a[href],summary,input:not(:disabled),select:not(:disabled),[tabindex="0"]');
      const first = items[0], last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      }
      if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("keydown", key); if (previous?.isConnected)
        previous.focus();
    };
  }, []);
  return <div className={centered || wide ? "detail-backdrop detail-backdrop--centered" : "detail-backdrop"}>
    <section ref={container} className={wide ? "persona-detail persona-detail--wide" : centered ? "confirmation-dialog" : "persona-detail"} role="dialog" aria-modal="true" aria-label={label}>
      <button className="detail-close" aria-label={closeLabel} onClick={onClose}>
        <Icon name="close" />
      </button>{children}</section>
  </div>;
}
