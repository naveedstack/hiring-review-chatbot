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
      <Button icon="refresh" className="shrink-0" onClick={onRetry}>
        Retry upload
      </Button>
    </section>
  );
}

export function UploadEmptyState() {
  return (
    <section className="bg-surface border border-border rounded p-2xl text-center flex flex-col items-center gap-sm">
      <Icon name="inbox" className="text-[32px] text-text-subtle" />
      <h3 className="font-headline text-headline-md text-on-surface">No resumes in this batch yet</h3>
      <p className="font-body text-body-md text-text-secondary max-w-[65ch]">
        Drop a folder or select multiple PDF resumes above to begin automated fact extraction and scoring.
      </p>
    </section>
  );
}
