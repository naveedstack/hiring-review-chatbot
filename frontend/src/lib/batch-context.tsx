"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { toBatchSummary } from "./adapters";
import { api } from "./api";
import type { BatchSummary } from "./types";
import { usePolling } from "./use-polling";

const STORAGE_KEY = "resume-review.currentBatch";

interface BatchContextValue {
  /** null = no batch chosen yet (none uploaded, or the API has none). undefined = still restoring. */
  batchId: string | null | undefined;
  summary: BatchSummary | undefined;
  batches: BatchSummary[];
  error: unknown;
  selectBatch: (id: string) => void;
  refresh: () => void;
}

const BatchContext = createContext<BatchContextValue | null>(null);

/** Current batch, remembered in localStorage (docs/FRONTEND_PLAN.md FD3). */
export function BatchProvider({ children }: { children: ReactNode }) {
  const [batchId, setBatchId] = useState<string | null | undefined>(undefined);

  const list = usePolling("batches", api.listBatches, {
    intervalMs: 3000,
    keepPolling: (items) => items.some((b) => !b.complete),
  });
  const batches = useMemo(() => (list.data ?? []).map(toBatchSummary), [list.data]);

  // Restore the remembered batch once the list is known; fall back to the newest batch.
  // While the list request is failing (API down) nothing is decided: screens show the error, not
  // "No batch yet", and the batch is restored when the API answers again.
  useEffect(() => {
    if (batchId !== undefined || list.loading || list.error !== undefined) return;
    const stored = typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
    const known = batches.find((b) => b.id === stored);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- one-time restore after the list loads
    setBatchId(known ? known.id : (batches[0]?.id ?? null));
  }, [batchId, batches, list.loading, list.error]);

  const selectBatch = useCallback(
    (id: string) => {
      window.localStorage.setItem(STORAGE_KEY, id);
      setBatchId(id);
      list.reload();
    },
    [list],
  );

  const value = useMemo<BatchContextValue>(
    () => ({
      batchId,
      summary: batches.find((b) => b.id === batchId),
      batches,
      error: list.error,
      selectBatch,
      refresh: list.reload,
    }),
    [batchId, batches, list.error, list.reload, selectBatch],
  );

  return <BatchContext.Provider value={value}>{children}</BatchContext.Provider>;
}

export function useBatch(): BatchContextValue {
  const value = useContext(BatchContext);
  if (!value) throw new Error("useBatch must be used inside <BatchProvider>");
  return value;
}
