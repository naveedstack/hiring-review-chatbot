import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";

export function UploadErrorNotice({
  title,
  message,
  onRetry,
}: {
  title: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <section
      role="alert"
      className="bg-mismatch-container border border-on-mismatch-container/20 rounded p-lg flex items-start justify-between gap-md"
    >
      <div className="flex items-start gap-md">
        <Icon name="error" className="text-[22px] text-on-mismatch-container mt-xs" />
        <div>
          <h3 className="font-headline text-headline-sm text-on-mismatch-container">{title}</h3>
          <p className="font-body text-body-md text-on-surface mt-xs">{message}</p>
        </div>
      </div>
      {onRetry && (
        <Button icon="refresh" className="shrink-0" onClick={onRetry}>
          Retry upload
        </Button>
      )}
    </section>
  );
}

export function UploadingNotice({ count, fraction }: { count: number; fraction: number }) {
  const percent = Math.round(fraction * 100);
  return (
    <section className="bg-surface border border-border rounded p-lg flex flex-col gap-sm" aria-live="polite">
      <div className="flex items-center gap-sm">
        <Icon name="cloud_upload" className="text-[20px] text-action" />
        <span className="font-headline text-headline-sm text-on-surface tabular-nums">
          Uploading {count} {count === 1 ? "file" : "files"} — {percent}%
        </span>
      </div>
      <div
        className="w-full h-2.5 bg-surface-muted rounded-full overflow-hidden"
        role="progressbar"
        aria-label="Upload progress"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className="h-full bg-action rounded-full" style={{ width: `${percent}%` }} />
      </div>
    </section>
  );
}

export function UploadEmptyState() {
  return (
    <section className="bg-surface border border-border rounded p-2xl text-center flex flex-col items-center gap-sm">
      <Icon name="inbox" className="text-[32px] text-text-subtle" />
      <h3 className="font-headline text-headline-md text-on-surface">No batch uploaded yet</h3>
      <p className="font-body text-body-md text-text-secondary max-w-[65ch]">
        Select a folder or several PDF resumes above to start fact extraction and scoring.
      </p>
    </section>
  );
}
