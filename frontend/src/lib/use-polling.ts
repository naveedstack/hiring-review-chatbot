"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export interface Loaded<T> {
  data: T | undefined;
  error: unknown;
  loading: boolean;
  reload: () => void;
}

/**
 * Load `fetcher` when `key` changes (null = nothing to load), then re-load every `intervalMs`
 * while `keepPolling(data)` is true and the tab is visible.
 */
export function usePolling<T>(
  key: string | null,
  fetcher: () => Promise<T>,
  options: { intervalMs?: number; keepPolling?: (data: T) => boolean } = {},
): Loaded<T> {
  const { intervalMs = 2000, keepPolling } = options;
  const [state, setState] = useState<{ key: string | null; data?: T; error?: unknown; loading: boolean }>({
    key,
    loading: key !== null,
  });
  const [tick, setTick] = useState(0);
  const fetcherRef = useRef(fetcher);
  const keepRef = useRef(keepPolling);
  useEffect(() => {
    fetcherRef.current = fetcher;
    keepRef.current = keepPolling;
  });

  const reload = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    if (key === null) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const run = async () => {
      try {
        const data = await fetcherRef.current();
        if (cancelled) return;
        setState({ key, data, loading: false });
        if (keepRef.current?.(data)) timer = setTimeout(schedule, intervalMs);
      } catch (error) {
        if (cancelled) return;
        setState((prev) => ({ key, data: prev.key === key ? prev.data : undefined, error, loading: false }));
        if (keepRef.current) timer = setTimeout(schedule, intervalMs * 2);
      }
    };
    const schedule = () => {
      if (document.visibilityState === "hidden") {
        timer = setTimeout(schedule, intervalMs);
        return;
      }
      void run();
    };
    void run();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [key, tick, intervalMs]);

  const current = state.key === key;
  return {
    data: current ? state.data : undefined,
    error: current ? state.error : undefined,
    loading: key !== null && (!current || state.loading),
    reload,
  };
}
