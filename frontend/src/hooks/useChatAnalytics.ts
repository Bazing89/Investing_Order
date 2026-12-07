import { useCallback, useEffect, useRef, useState } from "react";
import { getChatAnalytics, type AnalyticsRange, type ChatAnalytics } from "../api/analytics";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";

// range is compared by identity, so keep it in state rather than building it on every render
export function useChatAnalytics(range: AnalyticsRange) {
  const run = useAuthenticatedOperation();
  const [data, setData] = useState<ChatAnalytics | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // Responses for an older range are ignored, so fast switching never shows stale numbers.
  const generation = useRef(0);

  const reload = useCallback(async () => {
    const current = ++generation.current;
    setIsLoading(true);
    setError(null);
    try {
      const result = await run(token => getChatAnalytics(token, range));
      if (current === generation.current) setData(result);
    } catch (err) {
      if (current === generation.current) setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (current === generation.current) setIsLoading(false);
    }
  }, [run, range]);

  useEffect(() => {
    void reload();
    return () => { generation.current++; };
  }, [reload]);

  return { data, isLoading, error, reload };
}
