import type { ReactNode } from "react";
export function Sticky({ children }: { children: ReactNode }) {
  return (
    <div style={{ position: "sticky", top: 24, width: "100%" }}>{children}</div>
  );
}
