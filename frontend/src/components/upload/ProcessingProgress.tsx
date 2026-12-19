import { LinkButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";

export function ProcessingProgress({ total, done, complete }: { total: number; done: number; complete: boolean }) {
  const percent = total === 0 ? 0 : (done / total) * 100;
  return (
    <Card className="p-lg flex flex-col gap-md">
      <div className="flex flex-wrap items-center justify-between gap-md">
        <div className="flex items-center gap-sm">
          <Icon
            name={complete ? "task_alt" : "sync"}
            className={complete ? "text-[20px] text-on-success-container" : "text-[20px] text-action animate-spin"}
          />
          <span className="font-headline text-headline-sm text-on-surface tabular-nums" aria-live="polite">
            {complete ? `Finished — ${total} files processed` : `Processing ${total} files — ${done} done`}
          </span>
        </div>
        <LinkButton
          href="/ranking"
          gap="sm"
          trailingIcon="arrow_forward"
          className="focus:outline-none focus:ring-2 focus:ring-action focus:ring-offset-2 transition-colors duration-120 ease-out"
        >
          View ranking
        </LinkButton>
      </div>
      <div
        className="w-full h-2.5 bg-surface-muted rounded-full overflow-hidden"
        role="progressbar"
        aria-label="Batch processing progress"
        aria-valuenow={done}
        aria-valuemin={0}
        aria-valuemax={total}
      >
        <div
          className="h-full bg-action rounded-full transition-[width] duration-300"
          style={{ width: `${percent.toFixed(1)}%` }}
        />
      </div>
      {!complete && (
        <p className="font-body text-body-sm text-text-muted">
          The ranking fills in as files finish. You can leave this page; processing continues on the server.
        </p>
      )}
    </Card>
  );
}
