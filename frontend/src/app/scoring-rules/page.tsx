import type { Metadata } from "next";
import { CriteriaTable } from "@/components/scoring-rules/CriteriaTable";
import { GateDefinitions } from "@/components/scoring-rules/GateDefinitions";
import { RuleSection } from "@/components/scoring-rules/RuleSection";
import { PageHeader } from "@/components/ui/PageHeader";
import { batchSummary } from "@/lib/mock-data";

export const metadata: Metadata = { title: "Scoring Rules" };

/** Read-only summary of docs/Scoring Rules – Excel & Cost Accountant.md (the authoritative source). */
export default function ScoringRulesPage() {
  return (
    <main className="flex-1 p-lg max-w-[1000px] w-full mx-auto flex flex-col gap-lg">
      <PageHeader
        title="Scoring Rules (Reference)"
        description="Read-only specification of how candidate scores, eligibility gates, and rankings are calculated for this role."
      />

      <CriteriaTable />

      <RuleSection title="2. Tenure Rule">
        <ul className="list-disc pl-lg flex flex-col gap-xs font-body text-body-md text-text-secondary">
          <li>
            Evidence only counts when performed in a single job lasting <strong>at least 12 months</strong>.
          </li>
          <li>
            Separate short jobs are <strong>never added together</strong> to reach 12 months.
          </li>
          <li>
            Jobs ending in <strong>&quot;Present&quot;</strong> are calculated through the evaluation date (
            <strong>{batchSummary.evaluationDate}</strong>).
          </li>
          <li>
            Items listed only in a Skills section (not tied to a qualifying job) are excluded and shown under
            &quot;Considered but not counted&quot;.
          </li>
        </ul>
      </RuleSection>

      <RuleSection title="3. Eligibility Gates (Accounting Degree & Advanced Excel)" gap="md">
        <GateDefinitions />
      </RuleSection>

      <RuleSection title="4. Ranking Order">
        <ol className="list-decimal pl-lg flex flex-col gap-xs font-body text-body-md text-text-secondary">
          <li>
            <strong>Group 1 — Both gates met</strong> is listed first, sorted by Total score descending.
          </li>
          <li>
            <strong>Group 2 — All other candidates</strong> follows, sorted by Total score descending.
          </li>
          <li>
            Candidates with identical Total scores within a group share the same rank (e.g., <strong>3=, 3=</strong>)
            and are listed alphabetically by last name; the next rank skips (e.g., <strong>5</strong>).
          </li>
        </ol>
      </RuleSection>
    </main>
  );
}
