import { useEffect, useState } from "react";
export type PageId = "home" | "chat" | "documents" | "interview" | "personas" | "analytics" | "admin";
export type RouteId = PageId | "login" | "register";
export const CONTRIBUTION_STEPS = [
  { id: "preparation", label: "Preparation" }, { id: "documents", label: "Documents" },
  { id: "interview", label: "Interview" }, { id: "review", label: "Review" },
  { id: "processing", label: "Processing" }, { id: "sharing", label: "Sharing" },
] as const;
export type ContributionStep = typeof CONTRIBUTION_STEPS[number]["id"];
export interface Route {
  id: RouteId;
  step?: ContributionStep;
  interviewId?: string;
}
const ROUTES: readonly string[] = ["home", "chat", "documents", "interview", "personas", "analytics", "admin", "login", "register"];
export function isAuthRoute(id: RouteId) { return id === "login" || id === "register"; }
export function parseRoute(hash: string): Route {
  const [path, query] = hash.replace(/^#\/?/, "").split("?");
  const id = path === "embeddings" ? "analytics" : path === "agents" ? "personas" : ROUTES.includes(path) ? path as RouteId : "home";
  if (id === "documents")
    return { id, step: "documents" };
  if (id !== "interview")
    return { id };
  const requested = new URLSearchParams(query).get("step");
  const step = CONTRIBUTION_STEPS.find(item => item.id === requested)?.id ?? "preparation";
  const interviewId = new URLSearchParams(query).get("interview");
  return interviewId ? { id, step, interviewId } : { id, step };
}
export function routeHash(route: Route | RouteId) {
  const target = typeof route === "string" ? { id: route } : route;
  return `#/${target.id}${target.id === "interview" && target.step ? `?step=${target.step}${target.interviewId ? "&interview=" + encodeURIComponent(target.interviewId) : ""}` : ""}`;
}
export function navigate(route: Route | RouteId, { replace = false }: {
  replace?: boolean;
} = {}) {
  const hash = routeHash(route);
  if (window.location.hash === hash)
    return;
  if (replace) {
    window.history.replaceState(null, "", hash);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  }
  else
    window.location.hash = hash;
}
export function useHashRoute() {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash));
  useEffect(() => { const sync = () => setRoute(parseRoute(window.location.hash)); window.addEventListener("hashchange", sync); return () => window.removeEventListener("hashchange", sync); }, []);
  return route;
}
