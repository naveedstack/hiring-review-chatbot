"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ApiError, exportBatch } from "@/lib/api";

/**
 * Downloads the batch as an Excel file (Ranking, Evidence and Scoring Rules tabs). The backend
 * builds the file from the same stored scores the screens show; nothing is computed here.
 * Disabled until every file in the batch is processed, because the export needs every resume.
 */
export function ExportButton({ batchId, ready }: { batchId: string; ready: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      const { blob, fileName } = await exportBatch(batchId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = fileName;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The export could not be created.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-xs">
      <Button
        icon="download"
        gap="sm"
        iconClassName="text-text-secondary"
        className="disabled:opacity-50 disabled:cursor-not-allowed"
        onClick={download}
        disabled={!ready || busy}
        title={ready ? undefined : "Available once every file in the batch is processed"}
      >
        {busy ? "Preparing export…" : "Export to Excel"}
      </Button>
      {error && (
        <p role="alert" className="font-body text-body-sm text-on-mismatch-container bg-mismatch-container rounded-md px-md py-xs">
          {error}
        </p>
      )}
    </div>
  );
}
