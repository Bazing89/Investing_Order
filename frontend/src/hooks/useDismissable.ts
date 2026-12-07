import { useEffect, type RefObject } from "react";
// The page owns whether its menu is open. Event listeners only exist while open.
export function useDismissable(open: boolean, onClose: () => void, container: RefObject<HTMLElement | null>) {
  useEffect(() => {
    if (!open)
      return;
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
        container.current?.querySelector<HTMLButtonElement>("button")?.focus();
      }
    };
    const outside = (event: PointerEvent) => {
      if (!container.current?.contains(event.target as Node))
        onClose();
    };
    const route = () => onClose();
    window.addEventListener("keydown", key);
    window.addEventListener("pointerdown", outside);
    window.addEventListener("hashchange", route);
    return () => { window.removeEventListener("keydown", key); window.removeEventListener("pointerdown", outside); window.removeEventListener("hashchange", route); };
  }, [open, onClose, container]);
}
