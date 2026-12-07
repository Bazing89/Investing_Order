import { useState, type KeyboardEvent, type PointerEvent } from "react";

// A small grip at the bottom of each document column. Dragging either one sets the height of
// both, since they share it. The height is remembered between visits.

const STORAGE_KEY = "documentColumnsHeight";
export const MIN_COLUMN_HEIGHT = 320;
const MAX_COLUMN_HEIGHT = 2000;
const KEY_STEP = 40;

const clamp = (height: number) => Math.round(Math.min(MAX_COLUMN_HEIGHT, Math.max(MIN_COLUMN_HEIGHT, height)));

/** The shared column height: null until the user drags, so the CSS default applies. */
export function useColumnHeight() {
  const [height, setHeight] = useState<number | null>(() => {
    try {
      const saved = Number(localStorage.getItem(STORAGE_KEY));
      return saved ? clamp(saved) : null;
    } catch { return null; }
  });
  const resize = (next: number) => {
    const value = clamp(next);
    setHeight(value);
    try { localStorage.setItem(STORAGE_KEY, String(value)); } catch { /* still resizes without storage */ }
  };
  return [height, resize] as const;
}

interface Props { height: number | null; onResize: (height: number) => void }

export function ColumnResizer({ height, onResize }: Props) {
  const [drag, setDrag] = useState<{ startY: number; startHeight: number } | null>(null);
  // the panel's current height, whether set by the user or by the CSS default
  const measured = (element: HTMLElement) => height ?? (element.closest(".document-panel")?.getBoundingClientRect().height || MIN_COLUMN_HEIGHT);
  const start = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    setDrag({ startY: event.clientY, startHeight: measured(event.currentTarget) });
  };
  const move = (event: PointerEvent<HTMLDivElement>) => {
    if (drag) onResize(drag.startHeight + event.clientY - drag.startY);
  };
  const end = () => setDrag(null);
  const key = (event: KeyboardEvent<HTMLDivElement>) => {
    const step = event.key === "ArrowDown" ? KEY_STEP : event.key === "ArrowUp" ? -KEY_STEP : 0;
    if (!step) return;
    event.preventDefault();
    onResize(measured(event.currentTarget) + step);
  };
  return <div className={"column-resizer" + (drag ? " column-resizer--dragging" : "")} role="separator" aria-orientation="horizontal"
    aria-label="Resize document columns" aria-valuemin={MIN_COLUMN_HEIGHT} aria-valuemax={MAX_COLUMN_HEIGHT}
    aria-valuenow={height ?? undefined} tabIndex={0} title="Drag to resize"
    onPointerDown={start} onPointerMove={move} onPointerUp={end} onPointerCancel={end} onKeyDown={key}>
    <svg viewBox="0 0 12 14" aria-hidden="true"><path d="M3 5l3-3 3 3M3 9l3 3 3-3" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
  </div>;
}
