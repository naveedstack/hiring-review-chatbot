import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { NotScoredBadge } from "@/components/unreadable/NotScoredBadge";
import type { UploadedFile } from "@/lib/types";

export function UnreadablePanel({
  files,
  retryableCount,
  onRetry,
  retrying,
}: {
  files: UploadedFile[];
  retryableCount: number;
  onRetry: () => void;
  retrying: boolean;
}) {
  if (files.length === 0) return null;
  return (
    <section className="bg-surface-subtle border border-border rounded p-lg flex flex-col gap-md">
      <div className="flex flex-wrap items-center justify-between gap-sm">
        <div className="flex items-center gap-sm">
          <Icon name="info" className="text-[20px] text-on-neutral-container" />
          <h3 className="font-headline text-headline-sm text-on-surface">
            Could not be assessed ({files.length}) — not scored
          </h3>
        </div>
        <div className="flex items-center gap-md">
          {retryableCount > 0 && (
            <Button icon="refresh" onClick={onRetry} disabled={retrying}>
              {retrying ? "Retrying…" : `Retry ${retryableCount} failed ${retryableCount === 1 ? "file" : "files"}`}
            </Button>
          )}
          <Link href="/could-not-be-assessed" className="font-label text-label-md text-action hover:underline">
            Open full list
          </Link>
        </div>
      </div>
      <p className="font-body text-body-md text-text-secondary">
        These files could not be read or processed automatically. They are excluded from ranking and are never given
        a score of zero.
      </p>
      <div className="bg-surface border border-border rounded divide-y divide-border">
        {files.map((file) => (
          <div key={file.id} className="px-md py-sm flex flex-wrap items-center justify-between gap-sm">
            <div className="font-body text-body-md text-on-surface">
              <span className="font-medium">{file.fileName}</span> —{" "}
              <span className="text-text-secondary">
                {file.status.kind === "unreadable" ? file.status.reason : "Could not be assessed"}
              </span>
            </div>
            <NotScoredBadge />
          </div>
        ))}
      </div>
    </section>
  );
}
