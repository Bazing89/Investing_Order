export type IconName = "chat" | "library" | "knowledge" | "chart" | "plus" | "search" | "arrow" | "attach" | "stop" | "mic" | "folder" | "close" | "menu" | "cluster" | "dots" | "trash" | "fileMove" | "unfile" | "edit" | "chevron" | "shield" | "filter" | "check" | "person" | "people" | "refresh" | "copy";
const paths: Record<IconName, string> = {
  shield: "M12 3 5 6v6c0 4 3 7 7 9 4-2 7-5 7-9V6l-7-3Zm-3 9 2 2 4-4",
  dots: "M5 12h1m5 0h1m5 0h1",
  trash: "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
  fileMove: "M20 10V7h-9L9 4H3v15h7m3-3h8m-3-3 3 3-3 3",
  unfile: "M20 10V7h-9L9 4H3v15h7m4-5 6 6m0-6-6 6",
  edit: "m4 16 11-11 4 4L8 20l-5 1Zm9-9 4 4",
  chevron: "m9 5 7 7-7 7",
  copy: "M8 8h12v13H8zM16 8V3H3v13h5",
  refresh: "M20 12a8 8 0 1 1-2.4-5.7M20 4v5h-5",
  filter: "M4 5h16l-6 7.5V19l-4 1.5v-8L4 5Z",
  check: "m5 12.5 4.5 4.5L19 7",
  person: "M12 11.5a3.75 3.75 0 1 0 0-7.5 3.75 3.75 0 0 0 0 7.5ZM5 20a7 7 0 0 1 14 0",
  people: "M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM6.5 19.5a5.5 5.5 0 0 1 11 0M5.5 11.5a2.25 2.25 0 1 0 0-4.5 2.25 2.25 0 0 0 0 4.5ZM18.5 11.5a2.25 2.25 0 1 0 0-4.5 2.25 2.25 0 0 0 0 4.5ZM2 18a4 4 0 0 1 5.2-3.8M22 18a4 4 0 0 0-5.2-3.8",
  chat: "M4 4h16v12H9l-5 4V4Z", library: "M4 4h5v16H4V4Zm7 0h4v16h-4V4Zm6 0h3v16h-3V4Z",
  knowledge: "M6 3h12v18H6V3Zm3 5h6M9 12h6M9 16h4", chart: "M4 20V11h4v9m2 0V4h4v16m2 0V8h4v12M3 20h18",
  plus: "M12 5v14M5 12h14", search: "M16 16l5 5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z",
  arrow: "M5 12h14m-6-6 6 6-6 6", attach: "m8 13 7-7a3 3 0 0 1 4 4l-9 9a5 5 0 0 1-7-7l9-9",
  stop: "M6 6h12v12H6z",
  mic: "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0V5Zm-3 6v1a6 6 0 0 0 12 0v-1M12 18v4m-4 0h8",
  folder: "M3 6h7l2 3h9v11H3V6Z", close: "m6 6 12 12M6 18 18 6", menu: "M4 6h16M4 12h16M4 18h16",
  cluster: "M7 7h.01M17 6h.01M12 12h.01M6 17h.01M18 17h.01M7 7l5 5 5-6M12 12l-6 5m6-5 6 5",
};
export function Icon({ name }: {
  name: IconName;
}) {
  return <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={paths[name]} />
  </svg>;
}
