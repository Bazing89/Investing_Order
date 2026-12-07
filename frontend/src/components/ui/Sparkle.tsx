// the twinkling sparkle used by the chat's suggested questions and the analytics highlights.
// its colour and twinkle come from workspace.css (.starter-sparkle), which every app page loads
export function Sparkle() {
  return <svg className="starter-sparkle" viewBox="0 0 24 24" aria-hidden="true">
    <path d="M12 2c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7Z" />
    <path className="starter-sparkle__small" d="M19 15c.25 1.9 1 2.65 2.9 2.9-1.9.25-2.65 1-2.9 2.9-.25-1.9-1-2.65-2.9-2.9 1.9-.25 2.65-1 2.9-2.9Z" />
  </svg>;
}
