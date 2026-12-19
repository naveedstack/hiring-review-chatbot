import { Icon } from "@/components/ui/Icon";
import { batchSummary } from "@/lib/mock-data";

export function TopBar() {
  return (
    <header className="h-14 bg-surface border-b border-border px-lg flex items-center justify-between gap-md sticky top-0 z-20">
      <div className="flex items-center gap-md">
        <h1 className="font-headline text-headline-sm text-primary">Resume Review — Excel &amp; Cost Accountant</h1>
      </div>
      <div className="flex items-center gap-sm">
        <div className="inline-flex items-center gap-xs px-md py-xs rounded-md bg-surface-subtle border border-border text-on-surface">
          <Icon name="folder_open" className="text-[16px] text-text-secondary" />
          <span className="font-label text-label-md tabular-nums">
            Batch: {batchSummary.label} — {batchSummary.fileCount} files
          </span>
          <Icon name="expand_more" className="text-[16px] text-text-muted" />
        </div>
        <div className="inline-flex items-center gap-xs px-md py-xs rounded-md bg-neutral-container text-on-neutral-container">
          <Icon name="calendar_today" className="text-[15px]" />
          <span className="font-label text-label-md">Evaluation date: {batchSummary.evaluationDate}</span>
        </div>
      </div>
    </header>
  );
}
