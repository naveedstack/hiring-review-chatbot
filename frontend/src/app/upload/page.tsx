import type { Metadata } from "next";
import { UploadView } from "@/components/upload/UploadView";
import { batchSummary, unreadableFiles, uploadCounters, uploadedFiles } from "@/lib/mock-data";

export const metadata: Metadata = { title: "Upload & Processing" };

export default function UploadPage() {
  return (
    <UploadView
      fileCount={batchSummary.fileCount}
      doneCount={batchSummary.doneCount}
      counters={uploadCounters}
      files={uploadedFiles}
      unreadable={unreadableFiles}
    />
  );
}
