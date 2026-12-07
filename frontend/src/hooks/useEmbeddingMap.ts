import { useCallback, useEffect, useRef, useState } from "react";
import { streamEmbeddingMap, type EmbeddingGroupBy, type EmbeddingMap, type EmbeddingProgress } from "../api/embeddings";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";

// Nothing loads until generate() is called: the layout can take a while to compute.
export function useEmbeddingMap() {
  const run = useAuthenticatedOperation();
  const [data, setData] = useState<EmbeddingMap | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [progress, setProgress] = useState<EmbeddingProgress | null>(null);
  const [error, setError] = useState<string | null>(null);
  // A new request aborts the earlier one, so a slow answer can't overwrite a newer one.
  const active = useRef<AbortController | null>(null);

  const generate = useCallback(async (groupBy: EmbeddingGroupBy) => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setIsLoading(true);
    setError(null);
    setProgress({ stage: "starting", progress: 0 });
    try {
      const result = await run(token => streamEmbeddingMap(token, groupBy, next => {
        if (!controller.signal.aborted) setProgress(next);
      }, controller.signal));
      if (!controller.signal.aborted) setData(result);
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false);
        setProgress(null);
      }
    }
  }, [run]);

  useEffect(() => () => active.current?.abort(), []);

  return { data, isLoading, progress, error, generate };
}
