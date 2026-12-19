"use client";

import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState, NoBatchState } from "@/components/ui/States";
import { toUnreadable } from "@/lib/adapters";
import { api } from "@/lib/api";
import { useBatch } from "@/lib/batch-context";
import { usePolling } from "@/lib/use-polling";
import { UnreadableTable } from "./UnreadableTable";

export function UnreadableView() {
  const { batchId, error: listError, refresh } = useBatch();
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<unknown>(null);
  const [queued, setQueued] = useState<number | null>(null);
  const result = usePolling(batchId ?? null, () => api.unreadable(batchId!), {
    intervalMs: 3000,
    keepPolling: (u) => !u.complete,
  });
  const files = useMemo(() => (result.data ? toUnreadable(result.data) : []), [result.data]);
  const retryable = files.filter((f) => f.retryable).length;

  async function retry() {
    if (!batchId) return;
    setRetrying(true);
    setRetryError(null);
    try {
      const { queued: count } = await api.retry(batchId);
      setQueued(count);
      result.reload();
      refresh();
    } catch (error) {
      setRetryError(error);
    } finally {
      setRetrying(false);
    }
  }

  if (batchId === undefined) {
    return listError ? <ErrorState error={listError} onRetry={refresh} /> : <LoadingState label="Loading batches…" />;
  }
  if (batchId === null) return <NoBatchState />;
  if (!result.data) {
    return result.error ? <ErrorState error={result.error} onRetry={result.reload} /> : <LoadingState label="Loading files…" />;
  }

  return (
    <>
      {retryable > 0 && (
        <section className="bg-surface border border-border rounded p-md flex flex-wrap items-center justify-between gap-md">
          <p className="font-body text-body-md text-on-surface">
            {retryable} {retryable === 1 ? "file" : "files"} failed for a temporary reason (AI service quota or error)
            and can be processed again. Unreadable files cannot be retried.
          </p>
          <Button icon="refresh" onClick={retry} disabled={retrying}>
            {retrying ? "Retrying…" : "Retry failed files"}
          </Button>
        </section>
      )}
      {queued !== null && (
        <p role="status" className="font-body text-body-sm text-text-secondary">
          {queued} {queued === 1 ? "file was" : "files were"} queued again. Progress shows on the Upload page.
        </p>
      )}
      {retryError !== null && <ErrorState title="Retry failed" error={retryError} />}
      {files.length === 0 ? (
        <EmptyState icon="task_alt" title="Every file was assessed">
          {result.data.complete ? "No file in this batch needs manual review for readability." : "Processing is still running."}
        </EmptyState>
      ) : (
        <UnreadableTable files={files} />
      )}
    </>
  );
}
