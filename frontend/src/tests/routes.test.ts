import { describe, it, expect } from "vitest";
import { parseRoute, routeHash } from "../routing/routes";
describe("route parsing", () => {
  it("validates destinations and preserves supported contribution steps", () => {
    expect(parseRoute("#/interview?step=review")).toEqual({ id: "interview", step: "review" });
    expect(routeHash(parseRoute("#/interview?step=review"))).toBe("#/interview?step=review");
    expect(parseRoute("#/interview?step=unknown")).toEqual({ id: "interview", step: "preparation" });
    expect(parseRoute("#/documents")).toEqual({ id: "documents", step: "documents" });
    expect(parseRoute("#/embeddings")).toEqual({ id: "analytics" });
    expect(routeHash(parseRoute("#/embeddings"))).toBe("#/analytics");
    for (const hash of ["#personas", "#/personas", "#agents", "#/agents"]) {
      expect(parseRoute(hash)).toEqual({ id: "personas" });
    }
    expect(parseRoute("#https://example.com")).toEqual({ id: "home" });
    expect(parseRoute("")).toEqual({ id: "home" });
    expect(parseRoute("#/home")).toEqual({ id: "home" });
  });
});
