import { useCallback, useEffect, useRef, useState } from "react";

import { searchDocuments } from "@/api/endpoints";
import { isCancellationError } from "@/api/errors";
import type { SearchRequest, SearchResponse } from "@/types/api";

export function useSearch() {
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [lastRequest, setLastRequest] = useState<SearchRequest | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const runSearch = useCallback(async (payload: SearchRequest) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;

    setLoading(true);
    setError(null);
    setLastRequest(payload);
    const started = performance.now();

    try {
      const result = await searchDocuments(payload, controller.signal);
      if (controller.signal.aborted) return null;
      setResponse(result);
      setLatencyMs(performance.now() - started);
      return result;
    } catch (err) {
      if (isCancellationError(err) || controller.signal.aborted) return null;
      setResponse(null);
      setLatencyMs(null);
      setError(err instanceof Error ? err.message : "Search failed.");
      return null;
    } finally {
      if (controllerRef.current === controller) {
        setLoading(false);
        controllerRef.current = null;
      }
    }
  }, []);

  const clearResults = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setResponse(null);
    setError(null);
    setLatencyMs(null);
    setLastRequest(null);
    setLoading(false);
  }, []);

  const clearError = useCallback(() => setError(null), []);

  return { response, loading, error, latencyMs, lastRequest, runSearch, clearResults, clearError };
}
