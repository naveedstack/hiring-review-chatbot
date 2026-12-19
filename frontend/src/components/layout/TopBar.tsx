"use client";

import { Icon } from "@/components/ui/Icon";
import { useBatch } from "@/lib/batch-context";

export function TopBar() {
  const { batches, batchId, summary, selectBatch } = useBatch();

  return (
    <header className="h-14 bg-surface border-b border-border px-lg flex items-center justify-between gap-md sticky top-0 z-20">
      <div className="flex items-center gap-md">
        <h1 className="font-headline text-headline-sm text-primary">Resume Review — Excel &amp; Cost Accountant</h1>
      </div>
      <div className="flex items-center gap-sm">
        {batches.length > 0 && (
          <label className="relative inline-flex items-center gap-xs pl-md pr-xs py-xs rounded-md bg-surface-subtle border border-border text-on-surface focus-within:ring-2 focus-within:ring-primary">
            <Icon name="folder_open" className="text-[16px] text-text-secondary" />
            <span className="sr-only">Current batch</span>
            <select
              value={batchId ?? ""}
              onChange={(event) => selectBatch(event.target.value)}
              className="appearance-none bg-transparent pr-lg font-label text-label-md tabular-nums text-on-surface focus:outline-none cursor-pointer"
            >
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  Batch: {b.label} — {b.fileCount} files{b.complete ? "" : " (processing)"}
                </option>
              ))}
            </select>
            <Icon name="expand_more" className="text-[16px] text-text-muted absolute right-xs pointer-events-none" />
          </label>
        )}
        {summary && (
          <div className="inline-flex items-center gap-xs px-md py-xs rounded-md bg-neutral-container text-on-neutral-container">
            <Icon name="calendar_today" className="text-[15px]" />
            <span className="font-label text-label-md">Evaluation date: {summary.evaluationDate}</span>
          </div>
        )}
      </div>
    </header>
  );
}
