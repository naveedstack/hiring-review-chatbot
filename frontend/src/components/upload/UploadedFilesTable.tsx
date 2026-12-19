import Link from "next/link";
import { TableCard } from "@/components/ui/Card";
import { DuplicateBadge } from "@/components/ui/DuplicateBadge";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { FileStatus, UploadedFile } from "@/lib/types";

function FileStatusBadge({ status }: { status: FileStatus }) {
  switch (status.kind) {
    case "assessed":
      return (
        <StatusBadge tone="success" icon="check_circle" numeric>
          Assessed · {status.total}
        </StatusBadge>
      );
    case "extracting":
      return (
        <StatusBadge tone="info" icon="fact_check">
          Extracting facts
        </StatusBadge>
      );
    case "reading":
      return (
        <StatusBadge tone="info" icon="article">
          Reading
        </StatusBadge>
      );
    case "queued":
      return (
        <StatusBadge tone="neutral" icon="schedule">
          Queued
        </StatusBadge>
      );
    case "unreadable":
      return (
        <StatusBadge tone="neutral" icon="description">
          Could not be assessed
        </StatusBadge>
      );
  }
}

function Notes({ file }: { file: UploadedFile }) {
  const parts = [];
  if (file.unusualText) {
    parts.push(
      <StatusBadge key="unusual" tone="safety" icon="shield" iconSize={14}>
        Unusual text detected
      </StatusBadge>,
    );
  }
  if (file.needsReview) {
    parts.push(
      <StatusBadge key="review" tone="warning" icon="flag" iconSize={14}>
        Needs review
      </StatusBadge>,
    );
  }
  if (file.duplicates.length > 0) {
    parts.push(<DuplicateBadge key="duplicate" duplicates={file.duplicates} />);
  }
  if (file.status.kind === "unreadable") {
    parts.push(
      <span key="reason" className="font-body text-body-sm text-text-secondary">
        {file.status.reason}
      </span>,
    );
  }
  return parts.length ? <div className="flex flex-wrap items-center gap-xs">{parts}</div> : null;
}

export function UploadedFilesTable({ files }: { files: UploadedFile[] }) {
  return (
    <TableCard
      title="Uploaded files"
      aside={<span className="font-body text-body-sm text-text-muted tabular-nums">{files.length} files</span>}
    >
      <div className="max-h-[520px] overflow-y-auto">
        <table className="w-full text-left border-collapse">
          <thead className="bg-surface-subtle border-b border-border sticky top-0 z-10">
            <tr>
              <th scope="col" className="px-lg py-sm font-label text-label-md text-text-secondary">
                File name
              </th>
              <th scope="col" className="px-md py-sm font-label text-label-md text-text-secondary">
                Candidate
              </th>
              <th scope="col" className="px-md py-sm font-label text-label-md text-text-secondary text-right">
                Pages
              </th>
              <th scope="col" className="px-md py-sm font-label text-label-md text-text-secondary">
                Status
              </th>
              <th scope="col" className="px-lg py-sm font-label text-label-md text-text-secondary">
                Notes &amp; flags
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {files.map((file) => (
              <tr key={file.id} className="hover:bg-surface-subtle">
                <td className="px-lg py-sm font-label text-label-lg text-on-surface break-all">{file.fileName}</td>
                <td className="px-md py-sm font-body text-body-md whitespace-nowrap">
                  {file.status.kind === "assessed" && file.candidateName ? (
                    <Link href={`/candidates/${file.id}`} className="text-action hover:underline">
                      {file.candidateName}
                    </Link>
                  ) : (
                    <span className="text-text-subtle">—</span>
                  )}
                </td>
                <td className="px-md py-sm font-body text-body-md text-text-secondary text-right tabular-nums">
                  {file.pages ?? "—"}
                </td>
                <td className="px-md py-sm whitespace-nowrap">
                  <FileStatusBadge status={file.status} />
                </td>
                <td className="px-lg py-sm">
                  <Notes file={file} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </TableCard>
  );
}
