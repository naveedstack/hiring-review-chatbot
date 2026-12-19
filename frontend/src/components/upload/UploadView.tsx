"use client";

import { useState } from "react";
import { PageHeader } from "@/components/ui/PageHeader";
import { SegmentedControl } from "@/components/ui/SegmentedControl";
import type { UnreadableFile, UploadedFile } from "@/lib/types";
import { Dropzone } from "./Dropzone";
import { ProcessingProgress } from "./ProcessingProgress";
import { UnreadablePanel } from "./UnreadablePanel";
import { UploadedFilesTable } from "./UploadedFilesTable";
import { UploadEmptyState, UploadErrorNotice } from "./UploadStateNotices";
import { UploadStats } from "./UploadStats";

type UploadState = "processing" | "empty" | "error";

const stateOptions: { value: UploadState; label: string }[] = [
  { value: "processing", label: "Processing" },
  { value: "empty", label: "Empty state" },
  { value: "error", label: "Error state" },
];

interface UploadViewProps {
  fileCount: number;
  doneCount: number;
  counters: { uploaded: number; assessed: number; processing: number; unreadable: number };
  files: UploadedFile[];
  unreadable: UnreadableFile[];
}

export function UploadView({ fileCount, doneCount, counters, files, unreadable }: UploadViewProps) {
  const [state, setState] = useState<UploadState>("processing");

  return (
    <main className="flex-1 p-lg max-w-[1200px] w-full mx-auto flex flex-col gap-lg">
      <PageHeader
        title="Upload & Processing"
        description="Upload candidate resume PDFs in bulk to extract verbatim job evidence and score against fixed rules."
        actions={
          <SegmentedControl
            ariaLabel="Preview upload states"
            options={stateOptions}
            value={state}
            onChange={setState}
          />
        }
      />

      <Dropzone />

      {state === "error" && (
        <UploadErrorNotice
          title="Upload failed — connection interrupted"
          message={`14 of ${fileCount} files could not be transferred due to a network timeout. No partial scores were saved for those files.`}
        />
      )}

      {state === "empty" && <UploadEmptyState />}

      {state === "processing" && (
        <div className="flex flex-col gap-lg">
          <ProcessingProgress total={fileCount} done={doneCount} />
          <UploadStats {...counters} />
          <UploadedFilesTable files={files} total={fileCount} />
          <UnreadablePanel files={unreadable} />
        </div>
      )}
    </main>
  );
}
