import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
export type ThemePreference = "light" | "dark";
const STORAGE_KEY = "langan.theme";
function readPreference(): ThemePreference {
  try { const saved = localStorage.getItem(STORAGE_KEY); return saved === "light" || saved === "dark" ? saved : "light"; }
  catch { return "light"; }
}
const ThemeContext = createContext<{ preference: ThemePreference; setPreference: (value: ThemePreference) => void } | null>(null);
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [preference, setPreference] = useState<ThemePreference>(readPreference);
  useEffect(() => {
    document.documentElement.dataset.theme = preference;
    try { localStorage.setItem(STORAGE_KEY, preference); } catch { /* Theme still works when storage is unavailable. */ }
  }, [preference]);
  return <ThemeContext.Provider value={{ preference, setPreference }}>{children}</ThemeContext.Provider>;
}
export function ThemeSelect() {
  const theme = useContext(ThemeContext);
  if (!theme) return null;
  return <label className="theme-select">Appearance<select value={theme.preference} onChange={event => theme.setPreference(event.target.value as ThemePreference)}>
    <option value="light">Light</option><option value="dark">Dark</option>
  </select></label>;
}
