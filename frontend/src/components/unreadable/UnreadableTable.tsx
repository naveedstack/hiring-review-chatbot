import { DuplicateBadge } from "@/components/ui/DuplicateBadge";
import { Icon } from "@/components/ui/Icon";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { UnreadableFile } from "@/lib/types";
import { NotScoredBadge } from "./NotScoredBadge";

export function UnreadableTable({ files }: { files: UnreadableFile[] }) {
  return (
    <section className="bg-surface border border-border rounded overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead className="bg-surface-subtle border-b border-border">
            <tr>
              <th scope="col" className="px-lg py-sm font-label text-label-md text-text-secondary">
                File name (as uploaded)
              </th>
              <th scope="col" className="px-md py-sm font-label text-label-md text-text-secondary">
                Reason
              </th>
              <th scope="col" className="px-md py-sm font-label text-label-md text-text-secondary">
                Uploaded
              </th>
              <th scope="col" className="px-lg py-sm font-label text-label-md text-text-secondary">
                Assessment status
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border text-body-md">
            {files.map((file) => (
              <tr key={file.id} className="hover:bg-surface-subtle">
                <td className="px-lg py-sm font-label text-label-lg text-on-surface">
                  <span className="flex items-center gap-sm">
                    <Icon name="description" className="text-[18px] text-text-muted shrink-0" />
                    <span className="break-all">{file.fileName}</span>
                  </span>
                </td>
                <td className="px-md py-sm text-text-secondary">{file.reason}</td>
                <td className="px-md py-sm text-text-muted tabular-nums whitespace-nowrap">{file.uploadedAt}</td>
                <td className="px-lg py-sm">
                  <div className="flex flex-col items-start gap-xs">
                    <NotScoredBadge />
                    <DuplicateBadge duplicates={file.duplicates} />
                    {file.retryable && (
                      <StatusBadge tone="info" icon="refresh" iconSize={14} labelSize="sm">
                        Can be retried
                      </StatusBadge>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
