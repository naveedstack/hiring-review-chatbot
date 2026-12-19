import { Icon } from "@/components/ui/Icon";
import { QuoteBlock } from "@/components/ui/QuoteBlock";
import { RatingBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { formatCitation } from "@/lib/format";
import type { CriterionEvidence, ExcludedEvidence, JobContext } from "@/lib/types";

/** Resume-reported dates kept visibly separate from calculated tenure (Scoring Rules §9). */
function JobMeta({ job }: { job: JobContext }) {
  return (
    <div className="flex flex-wrap items-center gap-md text-body-sm text-text-secondary">
      <span>
        <strong className="text-on-surface">{job.title ?? "Untitled role"}</strong>
        {job.employer && <> at {job.employer}</>}
      </span>
      {job.datesAsWritten && (
        <span className="px-sm py-xs rounded-sm bg-surface-subtle border border-border">
          Resume says: <strong className="text-on-surface">{job.datesAsWritten}</strong>
        </span>
      )}
      {job.calculatedTenure && (
        <span className="px-sm py-xs rounded-sm bg-surface-subtle border border-border tabular-nums">
          Calculated: <strong className="text-on-surface">{job.calculatedTenure}</strong>
        </span>
      )}
    </div>
  );
}

function ExcludedList({ items }: { items: ExcludedEvidence[] }) {
  return (
    <details className="border-t border-border pt-sm">
      <summary className="cursor-pointer font-label text-label-md text-text-secondary hover:text-on-surface select-none">
        Considered but not counted ({items.length} {items.length === 1 ? "item" : "items"})
      </summary>
      <div className="mt-sm flex flex-col gap-sm">
        {items.map((item, index) => (
          <div key={index} className="bg-surface-subtle border border-border rounded-md p-sm flex flex-col gap-xs">
            <div className="flex flex-wrap items-start justify-between gap-sm">
              <span className="font-body text-body-sm text-on-surface">&quot;{item.text}&quot;</span>
              <span className="px-sm py-xs rounded-md bg-neutral-container text-on-neutral-container font-label text-label-sm shrink-0">
                {item.reason}
              </span>
            </div>
            {item.where && <span className="font-body text-body-sm text-text-muted">{item.where}</span>}
          </div>
        ))}
      </div>
    </details>
  );
}

export function CriterionCard({ criterion, index }: { criterion: CriterionEvidence; index: number }) {
  const { result, displayOnly } = criterion;
  const badge = displayOnly ? (
    <StatusBadge tone="neutral" icon="info">
      {result.rating} · 0.00 pts
    </StatusBadge>
  ) : (
    <RatingBadge rating={result.rating} iconSize={15}>
      {result.rating} · {result.points} / {criterion.maxPoints}
    </RatingBadge>
  );

  const quote = criterion.quote ? (
    <QuoteBlock className="flex flex-col gap-xs">
      <span className="inline-flex items-center gap-xs font-label text-label-sm text-on-success-container">
        <Icon name="verified" className="text-[14px]" />
        <span>Quote checked against the resume text</span>
      </span>
      <p className="font-body text-body-md text-on-surface">&quot;{criterion.quote}&quot;</p>
      {criterion.citation && (
        <span className="font-body text-body-sm text-text-muted">{formatCitation(criterion.citation)}</span>
      )}
    </QuoteBlock>
  ) : (
    <p className="font-body text-body-sm text-text-muted">No supporting text found in the reviewed document.</p>
  );

  return (
    <article className="bg-surface border border-border rounded p-lg flex flex-col gap-md">
      <header className="flex flex-wrap items-start justify-between gap-md">
        <div>
          <h4 className="font-headline text-headline-sm text-on-surface">
            {index}. {criterion.heading}
            {displayOnly && <span className="text-body-sm font-normal text-text-secondary"> (0 pts · display only)</span>}
          </h4>
          {criterion.summary && <p className="font-body text-body-md text-text-secondary mt-xs">{criterion.summary}</p>}
        </div>
        {badge}
      </header>
      {criterion.missingFacts.length > 0 && (
        <div className="bg-warning-container/60 border border-on-warning-container/25 rounded-md px-md py-sm flex items-start gap-sm">
          <Icon name="help" className="text-[18px] text-on-warning-container mt-xs" />
          <div>
            <span className="font-label text-label-md text-on-warning-container">
              Missing {criterion.missingFacts.length === 1 ? "fact" : "facts"}:
            </span>
            <span className="font-body text-body-md text-on-surface ml-xs">{criterion.missingFacts.join("; ")}</span>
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
