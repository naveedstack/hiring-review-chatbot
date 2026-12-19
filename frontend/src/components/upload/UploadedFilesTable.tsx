import { TableCard } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { formatPoints } from "@/lib/format";
import type { FileStatus, UploadedFile } from "@/lib/types";

function FileStatusBadge({ status }: { status: FileStatus }) {
  switch (status.kind) {
    case "assessed":
      return (
        <StatusBadge tone="success" icon="check_circle" numeric>
          Assessed · {formatPoints(status.total)}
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

function NotesCell({ file }: { file: UploadedFile }) {
  if (file.unusualText) {
    return (
      <td className="px-lg py-sm">
        <StatusBadge tone="safety" icon="shield">
          Unusual text detected
        </StatusBadge>
      </td>
    );
  }
  const emphasis = file.status.kind === "unreadable" ? "text-text-secondary" : "text-text-muted";
  return <td className={`px-lg py-sm font-body text-body-sm ${emphasis}`}>{file.note}</td>;
}

export function UploadedFilesTable({ files, total }: { files: UploadedFile[]; total: number }) {
  return (
    <TableCard
      title="Uploaded files"
      aside={
        <span className="font-body text-body-sm text-text-muted">
          Showing {files.length} recent rows of {total}
        </span>
      }
    >
      <table className="w-full text-left border-collapse">
        <thead className="bg-surface-subtle border-b border-border">
          <tr>
            <th scope="col" className="px-lg py-sm font-label text-label-md text-text-secondary">
              File name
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
            <tr key={file.fileName} className="hover:bg-surface-subtle">
              <td className="px-lg py-sm font-label text-label-lg text-on-surface">{file.fileName}</td>
              <td className="px-md py-sm font-body text-body-md text-text-secondary text-right tabular-nums">
                {file.pages}
              </td>
              <td className="px-md py-sm">
                <FileStatusBadge status={file.status} />
              </td>
              <NotesCell file={file} />
            </tr>
          ))}
        </tbody>
      </table>
    </TableCard>
  );
}
