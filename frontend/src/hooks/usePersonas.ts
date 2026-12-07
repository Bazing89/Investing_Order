import { useCallback, useEffect, useRef, useState } from "react";
import { listPersonas, type Persona } from "../api/personas";
import { useAuthenticatedOperation } from "../auth/useAuthenticatedApi";

export function usePersonas() {
  const run = useAuthenticatedOperation();
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
  const reload = useCallback(async () => {
    const request = ++generation.current;
    setLoading(true);
    try {
      const result = await run(listPersonas);
      if (request !== generation.current) return;
      setPersonas(result); setError(null);
    } catch (err) {
      if (request !== generation.current) return;
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (request === generation.current) setLoading(false);
    }
  }, [run]);
  useEffect(() => {
    void reload();
    const focus = () => { void reload(); };
    window.addEventListener("focus", focus);
    return () => { generation.current++; window.removeEventListener("focus", focus); };
  }, [reload]);
  return { personas, loading, error, reload };
}
