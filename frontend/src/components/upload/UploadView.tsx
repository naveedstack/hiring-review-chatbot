"use client";

import { useMemo, useRef, useState } from "react";
import { ErrorState, errorMessage, LoadingState } from "@/components/ui/States";
import { PageHeader } from "@/components/ui/PageHeader";
import { toUploadedFiles } from "@/lib/adapters";
import { api, uploadBatch } from "@/lib/api";
import { useBatch } from "@/lib/batch-context";
import { usePolling } from "@/lib/use-polling";
import { Dropzone } from "./Dropzone";
import { ProcessingProgress } from "./ProcessingProgress";
import { UnreadablePanel } from "./UnreadablePanel";
import { UploadedFilesTable } from "./UploadedFilesTable";
import { UploadEmptyState, UploadErrorNotice, UploadingNotice } from "./UploadStateNotices";
import { UploadStats } from "./UploadStats";

type UploadPhase = { kind: "idle" } | { kind: "uploading"; count: number; fraction: number } | { kind: "failed"; message: string };

export function UploadView() {
  const { batchId, selectBatch, refresh, error: listError } = useBatch();
  const [phase, setPhase] = useState<UploadPhase>({ kind: "idle" });
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<unknown>(null);
  const lastFiles = useRef<File[]>([]);

  const status = usePolling(batchId ?? null, () => api.status(batchId!), {
    intervalMs: 2000,
    keepPolling: (s) => !s.complete,
  });
  const complete = status.data?.complete ?? false;
  const notAssessed = status.data?.not_assessed ?? 0;
  const unreadable = usePolling(
    batchId && complete && notAssessed > 0 ? `${batchId}:${notAssessed}` : null,
    () => api.unreadable(batchId!),
  );

  const files = useMemo(() => (status.data ? toUploadedFiles(status.data.files) : []), [status.data]);
  const failedFiles = files.filter((f) => f.status.kind === "unreadable");

  async function upload(selected: File[]) {
    lastFiles.current = selected;
    setPhase({ kind: "uploading", count: selected.length, fraction: 0 });
    try {
      const { batch_id } = await uploadBatch(selected, (fraction) =>
        setPhase({ kind: "uploading", count: selected.length, fraction }),
      );
      setPhase({ kind: "idle" });
      selectBatch(batch_id);
    } catch (error) {
      setPhase({ kind: "failed", message: errorMessage(error) });
    }
  }

  async function retry() {
    if (!batchId) return;
    setRetrying(true);
    setRetryError(null);
    try {
      await api.retry(batchId);
      status.reload();
      refresh();
    } catch (error) {
      setRetryError(error);
    } finally {
      setRetrying(false);
    }
  }

  const uploading = phase.kind === "uploading";

  return (
    <main className="flex-1 p-lg max-w-[1200px] w-full mx-auto flex flex-col gap-lg">
      <PageHeader
        title="Upload & Processing"
        description="Upload candidate resume PDFs in bulk to extract verbatim job evidence and score against fixed rules. Each upload starts a new batch."
      />
      <Dropzone onFiles={upload} disabled={uploading} />

      {phase.kind === "uploading" && <UploadingNotice count={phase.count} fraction={phase.fraction} />}
      {phase.kind === "failed" && (
        <UploadErrorNotice
          title="Upload failed"
          message={`${phase.message} No batch was created; nothing was scored.`}
          onRetry={() => upload(lastFiles.current)}
        />
      )}

      {batchId === undefined && !listError && <LoadingState label="Loading batches…" />}
      {batchId === undefined && Boolean(listError) && <ErrorState error={listError} onRetry={refresh} />}
      {batchId === null && !uploading && <UploadEmptyState />}

      {batchId && status.loading && !status.data && <LoadingState label="Loading batch status…" />}
      {batchId && status.error !== undefined && !status.data && <ErrorState error={status.error} onRetry={status.reload} />}

      {status.data && (
        <div className="flex flex-col gap-lg">
          <ProcessingProgress total={status.data.total_files} done={status.data.processed} complete={complete} />
          <UploadStats
            uploaded={status.data.total_files}
            assessed={status.data.assessed}
            processing={status.data.total_files - status.data.processed}
            unreadable={status.data.not_assessed}
          />
          {retryError !== null && <ErrorState title="Retry failed" error={retryError} />}
          <UnreadablePanel
            files={failedFiles}
            retryableCount={unreadable.data?.retryable.length ?? 0}
            onRetry={retry}
            retrying={retrying}
          />
          <UploadedFilesTable files={files} />
        </div>
      )}
    </main>
  );
}
