import Link from "next/link";
import { Icon } from "@/components/ui/Icon";
import { NotScoredBadge } from "@/components/unreadable/NotScoredBadge";
import type { UnreadableFile } from "@/lib/types";

export function UnreadablePanel({ files }: { files: UnreadableFile[] }) {
  return (
    <section className="bg-surface-subtle border border-border rounded p-lg flex flex-col gap-md">
      <div className="flex flex-wrap items-center justify-between gap-sm">
        <div className="flex items-center gap-sm">
          <Icon name="info" className="text-[20px] text-on-neutral-container" />
          <h3 className="font-headline text-headline-sm text-on-surface">Could not be assessed (not scored)</h3>
        </div>
        <Link href="/could-not-be-assessed" className="font-label text-label-md text-action hover:underline">
          Open full list
        </Link>
      </div>
      <p className="font-body text-body-md text-text-secondary">
        These files could not be read automatically. They are excluded from ranking and are never given a score of
        zero.
      </p>
      <div className="bg-surface border border-border rounded divide-y divide-border">
        {files.map((file) => (
          <div key={file.fileName} className="px-md py-sm flex flex-wrap items-center justify-between gap-sm">
            <div className="font-body text-body-md text-on-surface">
              <span className="font-medium">{file.fileName}</span> —{" "}
              <span className="text-text-secondary">{file.reason}</span>
            </div>
            <NotScoredBadge />
          </div>
        ))}
      </div>
    </section>
  );
}
