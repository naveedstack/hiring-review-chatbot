import { LinkButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";

export function ProcessingProgress({ total, done }: { total: number; done: number }) {
  const percent = total === 0 ? 0 : (done / total) * 100;

  return (
    <Card className="p-lg flex flex-col gap-md">
      <div className="flex flex-wrap items-center justify-between gap-md">
        <div className="flex items-center gap-sm">
          <Icon name="sync" className="text-[20px] text-action" />
          <span className="font-headline text-headline-sm text-on-surface tabular-nums">
            Processing {total} files — {done} done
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
        <div className="h-full bg-action rounded-full" style={{ width: `${percent.toFixed(1)}%` }} />
      </div>
    </Card>
  );
}
