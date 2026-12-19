import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CandidateHeader } from "@/components/candidate/CandidateHeader";
import { ChangeHistory } from "@/components/candidate/ChangeHistory";
import { CriterionCard } from "@/components/candidate/CriterionCard";
import { GateEvidenceCard } from "@/components/candidate/GateEvidenceCard";
import { UnusualTextPanel } from "@/components/candidate/UnusualTextPanel";
import { WorkHistoryTable } from "@/components/candidate/WorkHistoryTable";
import { Icon } from "@/components/ui/Icon";
import { candidateDetails, getCandidateDetail } from "@/lib/mock-data";

export function generateStaticParams() {
  return candidateDetails.map((candidate) => ({ candidateId: candidate.id }));
}

export async function generateMetadata({ params }: PageProps<"/candidates/[candidateId]">): Promise<Metadata> {
  const { candidateId } = await params;
  const candidate = getCandidateDetail(candidateId);
  return { title: candidate ? `${candidate.name} — Candidate Detail` : "Candidate Detail" };
}

export default async function CandidateDetailPage({ params }: PageProps<"/candidates/[candidateId]">) {
  const { candidateId } = await params;
  const candidate = getCandidateDetail(candidateId);
  if (!candidate) notFound();

  return (
    <main className="flex-1 p-lg max-w-[1160px] w-full mx-auto flex flex-col gap-lg">
      <div>
        <Link href="/ranking" className="inline-flex items-center gap-xs font-label text-label-md text-action hover:underline">
          <Icon name="arrow_back" className="text-[16px]" />
          <span>Back to Ranking</span>
        </Link>
      </div>

      <CandidateHeader candidate={candidate} />

      {candidate.unusualText.length > 0 && <UnusualTextPanel flags={candidate.unusualText} />}

      <section className="flex flex-col gap-md">
        <h3 className="font-headline text-headline-md text-primary">Scoring Criteria &amp; Verbatim Evidence</h3>
        {candidate.criteria.map((criterion, index) => (
          <CriterionCard key={criterion.key} criterion={criterion} index={index + 1} />
        ))}
      </section>

      <WorkHistoryTable entries={candidate.workHistory} />

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-md">
        <GateEvidenceCard title="Education (Degree gate)" evidence={candidate.education} />
        <GateEvidenceCard title="Excel evidence (Advanced Excel gate)" evidence={candidate.excel} />
      </section>

      <ChangeHistory entries={candidate.corrections} />
    </main>
  );
}
