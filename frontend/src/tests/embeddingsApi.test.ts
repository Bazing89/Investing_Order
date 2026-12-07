import { afterEach, describe, expect, it, vi } from "vitest";
import { streamEmbeddingMap } from "../api/embeddings";

// a response whose body arrives in the given pieces, split anywhere like real network chunks
function sse(...pieces: string[]) {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const piece of pieces) controller.enqueue(new TextEncoder().encode(piece));
      controller.close();
    },
  });
  return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

const result = { points: [], truncated: false, group_by: "persona" };

describe("streamEmbeddingMap", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("reports progress and resolves with the map", async () => {
    const fetch = vi.fn(async () => sse(
      'data: {"type":"progress","stage":"loading","progress":0.05}\n\ndata: {"type":"pro',
      'gress","stage":"layout","progress":0.5}\n\n',
      `data: ${JSON.stringify({ type: "result", map: result })}\n\n`,
    ));
    vi.stubGlobal("fetch", fetch);
    const seen: number[] = [];
    await expect(streamEmbeddingMap("t", "persona", p => seen.push(p.progress))).resolves.toEqual(result);
    expect(seen).toEqual([0.05, 0.5]);
    expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/api/embeddings/3d/stream?group_by=persona"), expect.objectContaining({ headers: { Authorization: "Bearer t" } }));
  });

  it("rejects with the server's error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => sse('data: {"type":"error","message":"Could not compute the embedding map."}\n\n')));
    await expect(streamEmbeddingMap("t", "employee", () => {})).rejects.toThrow("Could not compute the embedding map.");
  });

  it("keeps the HTTP status of a refused request", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Not Found" }), { status: 404 })));
    await expect(streamEmbeddingMap("t", "employee", () => {})).rejects.toMatchObject({ status: 404, message: "Not Found" });
  });
});
