import { Button, LinkButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { GateBadge } from "@/components/ui/StatusBadge";
import { formatPoints } from "@/lib/format";
import type { CandidateDetail } from "@/lib/types";
import { CorrectionAction } from "./CorrectionDrawer";

const groupLabels = {
  group1: "Group 1 — Both gates met",
  group2: "Group 2 — All other candidates",
} as const;

function ScoreBreakdown({ candidate }: { candidate: CandidateDetail }) {
  return (
    <div className="bg-surface-subtle border border-border rounded-md px-md py-sm font-body text-body-md text-on-surface tabular-nums">
      Materials invoicing <span className="font-semibold">{formatPoints(candidate.materialsInvoicing)}</span> + AR
      follow-through <span className="font-semibold">{formatPoints(candidate.arFollowThrough)}</span> = AR score{" "}
      <span className="font-semibold">{formatPoints(candidate.combinedAr)}</span> · Payroll{" "}
      <span className="font-semibold">{formatPoints(candidate.payroll)}</span> · Vendor AP{" "}
      <span className="text-text-secondary">{candidate.vendorAp} (0 pts)</span> · Total{" "}
      <span className="font-bold text-primary">{formatPoints(candidate.total)}</span>
    </div>
  );
}

function ReviewBanner({ reasons }: { reasons: string[] }) {
  return (
    <div className="bg-warning-container border border-on-warning-container/20 rounded-md px-md py-sm flex items-start gap-sm">
      <Icon name="flag" className="text-[20px] text-on-warning-container mt-xs" />
      <div>
        <span className="font-label text-label-md text-on-warning-container">Needs human review:</span>
        <span className="font-body text-body-md text-on-surface ml-xs">{reasons.join(" · ")}</span>
      </div>
    </div>
  );
}

export function CandidateHeader({ candidate }: { candidate: CandidateDetail }) {
  return (
    <Card className="p-lg flex flex-col gap-md">
      <div className="flex flex-wrap items-start justify-between gap-md">
        <div className="flex flex-col gap-xs">
          <div className="flex flex-wrap items-center gap-sm">
            <h2 className="font-headline text-headline-lg text-primary">{candidate.name}</h2>
            <span className="px-sm py-xs rounded-md bg-surface-muted text-on-surface font-label text-label-md tabular-nums">
              Rank {candidate.rank}
            </span>
            <span className="px-sm py-xs rounded-md bg-primary-muted text-primary font-label text-label-md">
              {groupLabels[candidate.group]}
            </span>
          </div>
          <p className="font-body text-body-sm text-text-muted">Source file: {candidate.fileName}</p>
          <div className="flex flex-wrap items-center gap-sm mt-xs">
            <GateBadge status={candidate.degreeGate} iconSize={15} label={`Accounting degree: ${candidate.degreeGate}`} />
            <GateBadge status={candidate.excelGate} iconSize={15} label={`Advanced Excel: ${candidate.excelGate}`} />
          </div>
        </div>

        <div className="flex flex-col items-end gap-sm">
          <div className="text-right">
            <div className="font-label text-label-md text-text-secondary">Total score</div>
            <div className="font-score text-score-lg text-primary tabular-nums">{formatPoints(candidate.total)} / 100</div>
          </div>
          <div className="flex flex-wrap items-center gap-sm">
            <LinkButton href="/chat" icon="forum">
              Ask about this candidate
            </LinkButton>
            <Button icon="open_in_new" iconClassName="text-text-secondary">
              Open original PDF
            </Button>
            <CorrectionAction criteria={candidate.criteria} />
          </div>
        </div>
      </div>

      <ScoreBreakdown candidate={candidate} />
      {candidate.reviewReasons.length > 0 && <ReviewBanner reasons={candidate.reviewReasons} />}
    </Card>
  );
}
