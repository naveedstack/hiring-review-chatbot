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
      {evidence.statement && <p className="font-body text-body-md text-on-surface font-medium">{evidence.statement}</p>}
      {evidence.quote && (
        <QuoteBlock>
          <p className="font-body text-body-sm text-on-surface">&quot;{evidence.quote}&quot;</p>
          {evidence.citation && (
            <span className="font-body text-body-sm text-text-muted">{formatCitation(evidence.citation)}</span>
          )}
        </QuoteBlock>
      )}
      <p className="font-body text-body-sm text-text-secondary">Reasoning: {evidence.reasoning}</p>
    </div>
  );
}
