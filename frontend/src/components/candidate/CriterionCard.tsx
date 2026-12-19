import { Icon } from "@/components/ui/Icon";
import { QuoteBlock } from "@/components/ui/QuoteBlock";
import { RatingBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { formatCitation, formatPoints } from "@/lib/format";
import type { CriterionEvidence, ExcludedEvidence, JobContext } from "@/lib/types";

/** Resume-reported dates kept visibly separate from calculated tenure (Scoring Rules §9). */
function JobMeta({ job }: { job: JobContext }) {
  return (
    <div className="flex flex-wrap items-center gap-md text-body-sm text-text-secondary">
      <span>
        <strong className="text-on-surface">{job.title}</strong> at {job.employer}
      </span>
      <span className="px-sm py-xs rounded-sm bg-surface-subtle border border-border">
        Resume says: <strong className="text-on-surface">{job.datesAsWritten}</strong>
      </span>
      <span className="px-sm py-xs rounded-sm bg-surface-subtle border border-border tabular-nums">
        Calculated: <strong className="text-on-surface">{job.calculatedMonths} months</strong>
      </span>
    </div>
  );
}

function ExcludedList({ items }: { items: ExcludedEvidence[] }) {
  const rows = items.map((item, index) => (
    <div
      key={index}
      className="bg-surface-subtle border border-border rounded-md p-sm flex flex-wrap items-center justify-between gap-sm"
    >
      <span className="font-body text-body-sm text-on-surface">{item.text}</span>
      <span className="px-sm py-xs rounded-md bg-neutral-container text-on-neutral-container font-label text-label-sm">
        {item.reason}
      </span>
    </div>
  ));

  return (
    <details className="border-t border-border pt-sm">
      <summary className="cursor-pointer font-label text-label-md text-text-secondary hover:text-on-surface select-none">
        Considered but not counted ({items.length} {items.length === 1 ? "item" : "items"})
      </summary>
      <div className="mt-sm flex flex-col gap-sm">{rows}</div>
    </details>
  );
}

export function CriterionCard({ criterion, index }: { criterion: CriterionEvidence; index: number }) {
  const { result, displayOnly } = criterion;

  const badge = displayOnly ? (
    <StatusBadge tone="neutral" icon="check_circle">
      {result.rating} · {formatPoints(0)} pts
    </StatusBadge>
  ) : (
    <RatingBadge rating={result.rating} iconSize={15}>
      {result.rating} · {formatPoints(result.points)} / {formatPoints(criterion.maxPoints)}
    </RatingBadge>
  );

  const quote = (
    <QuoteBlock className="flex flex-col gap-xs">
      {!displayOnly && criterion.verified && (
        <span className="inline-flex items-center gap-xs font-label text-label-sm text-on-success-container">
          <Icon name="verified" className="text-[14px]" />
          <span>Verified quote</span>
        </span>
      )}
      <p className="font-body text-body-md text-on-surface">&quot;{criterion.quote}&quot;</p>
      <span className={`font-body text-body-sm ${displayOnly ? "text-text-secondary" : "text-text-muted"}`}>
        {formatCitation(criterion.citation)}
      </span>
    </QuoteBlock>
  );

  return (
    <article className="bg-surface border border-border rounded p-lg flex flex-col gap-md">
      <header className="flex flex-wrap items-start justify-between gap-md">
        <div>
          <h4 className="font-headline text-headline-sm text-on-surface">
            {index}. {criterion.heading}
            {displayOnly && <span className="text-body-sm font-normal text-text-secondary"> (0 pts · display only)</span>}
          </h4>
          <p className="font-body text-body-md text-text-secondary mt-xs">{criterion.summary}</p>
        </div>
        {badge}
      </header>

      {criterion.missingFact && (
        <div className="bg-warning-container/60 border border-on-warning-container/25 rounded-md px-md py-sm flex items-start gap-sm">
          <Icon name="help" className="text-[18px] text-on-warning-container mt-xs" />
          <div>
            <span className="font-label text-label-md text-on-warning-container">Missing fact:</span>
            <span className="font-body text-body-md text-on-surface ml-xs">{criterion.missingFact}</span>
          </div>
        </div>
      )}

      {criterion.job ? (
        <div className="flex flex-col gap-sm">
          <JobMeta job={criterion.job} />
          {quote}
        </div>
      ) : (
        quote
      )}

      {criterion.excluded.length > 0 && <ExcludedList items={criterion.excluded} />}
    </article>
  );
}
