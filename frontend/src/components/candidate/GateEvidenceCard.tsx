import { Icon } from "@/components/ui/Icon";
import { QuoteBlock } from "@/components/ui/QuoteBlock";
import { GateBadge } from "@/components/ui/StatusBadge";
import { formatCitation } from "@/lib/format";
import type { GateEvidence } from "@/lib/types";

export function GateEvidenceCard({ title, evidence }: { title: string; evidence: GateEvidence }) {
  return (
    <div className="bg-surface border border-border rounded p-lg flex flex-col gap-sm">
      <div className="flex items-center justify-between gap-sm">
        <h3 className="font-headline text-headline-sm text-on-surface">{title}</h3>
        <GateBadge status={evidence.status} />
      </div>
      <p className="font-body text-body-md text-on-surface">{evidence.reason}</p>
      {evidence.quotes.map((quote, index) => (
        <QuoteBlock key={index}>
          <p className="font-body text-body-sm text-on-surface">&quot;{quote.text}&quot;</p>
          <span className="font-body text-body-sm text-text-muted">{formatCitation(quote.citation)}</span>
        </QuoteBlock>
      ))}
      {evidence.flags.map((flag) => (
        <p key={flag} className="font-body text-body-sm text-on-warning-container flex items-start gap-xs">
          <Icon name="flag" className="text-[16px] mt-[2px]" />
          <span>{flag}</span>
        </p>
      ))}
      {evidence.status === "Unverified" && (
        <p className="font-body text-body-sm text-text-secondary">
          Unverified prompts human review — it is never an automatic rejection.
        </p>
      )}
    </div>
  );
}
