import { API_URL, ApiError, readErrorMessage } from "./client";

/** Whose knowledge the points are coloured by. */
export type EmbeddingGroupBy = "employee" | "persona";

/** Response of GET /api/embeddings/3d (see backend/app/services/EmbeddingMap/README.md). */
export interface EmbeddingPoint {
  id: number;
  x: number;
  y: number;
  z: number;
  // The employee who owns the chunk's document, or a persona built from it (see group_by).
  category: string;
  text_preview: string;
}

export interface EmbeddingMap {
  points: EmbeddingPoint[];
  // More chunks exist than the backend projects; only the first ones are shown.
  truncated: boolean;
  group_by: EmbeddingGroupBy;
}

export interface EmbeddingProgress {
  stage: string;
  // 0 to 1
  progress: number;
}

type StreamEvent =
  | ({ type: "progress" } & EmbeddingProgress)
  | { type: "result"; map: EmbeddingMap }
  | { type: "error"; message: string };

// The first projection after a backend restart compiles UMAP, which can take about half a minute.
/** Computes the map with progress updates (GET /api/embeddings/3d/stream, server-sent events). */
export async function streamEmbeddingMap(
  token: string,
  groupBy: EmbeddingGroupBy,
  onProgress: (progress: EmbeddingProgress) => void,
  signal?: AbortSignal,
): Promise<EmbeddingMap> {
  let resp: Response;
  try {
    resp = await fetch(`${API_URL}/api/embeddings/3d/stream?group_by=${groupBy}`, {
      headers: { Authorization: `Bearer ${token}` },
      signal,
    });
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new ApiError("Cannot reach the server. Check that the backend is running and try again.", 0);
  }
  if (!resp.ok) throw new ApiError(await readErrorMessage(resp), resp.status);
  if (!resp.body) throw new Error(`The server returned ${resp.status}.`);

  const reader = resp.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const blocks = (buffer + value).split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const line of blocks.flatMap(block => block.split("\n"))) {
      if (!line.startsWith("data:")) continue;
      const event = JSON.parse(line.slice("data:".length).trim()) as StreamEvent;
      if (event.type === "progress") onProgress({ stage: event.stage, progress: event.progress });
      else if (event.type === "result") return event.map;
      else throw new Error(event.message);
    }
  }
  throw new Error("The server stopped before the map was ready.");
}
