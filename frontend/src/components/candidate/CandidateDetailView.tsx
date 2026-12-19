"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo } from "react";
import { Icon } from "@/components/ui/Icon";
import { EmptyState, ErrorState, LoadingState, NoBatchState } from "@/components/ui/States";
import { NotScoredBadge } from "@/components/unreadable/NotScoredBadge";
import { toCandidate } from "@/lib/adapters";
import { api, ApiError } from "@/lib/api";
import { useBatch } from "@/lib/batch-context";
import { usePolling } from "@/lib/use-polling";
import type { CandidateDetail, NotAssessedCandidate } from "@/lib/types";
import { CandidateHeader } from "./CandidateHeader";
import { CriterionCard } from "./CriterionCard";
import { DuplicatePanel } from "./DuplicatePanel";
import { GateEvidenceCard } from "./GateEvidenceCard";
import { UnusualTextPanel } from "./UnusualTextPanel";
import { WorkHistoryTable } from "./WorkHistoryTable";

function Assessed({ candidate }: { candidate: CandidateDetail }) {
  return (
    <>
      <CandidateHeader candidate={candidate} />
      <DuplicatePanel duplicates={candidate.duplicates} />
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
      {(candidate.verification.dropped.length > 0 || candidate.verification.adjustments.length > 0) && (
        <details className="bg-surface border border-border rounded p-lg">
          <summary className="cursor-pointer font-headline text-headline-sm text-on-surface select-none">
            Quote checks ({candidate.verification.dropped.length} removed, {candidate.verification.adjustments.length}{" "}
            adjusted)
          </summary>
          <p className="font-body text-body-sm text-text-secondary mt-sm">
            Extracted facts whose quote could not be found in the resume were removed before scoring; tags that the
            quoted text did not support were adjusted.
          </p>
          <ul className="mt-sm flex flex-col gap-xs font-body text-body-sm text-on-surface">
            {candidate.verification.dropped.map((d, i) => (
              <li key={`d${i}`}>
                <span className="font-medium">Removed</span> ({d.field}): {d.reason}
              </li>
            ))}
            {candidate.verification.adjustments.map((a, i) => (
              <li key={`a${i}`}>
                <span className="font-medium">Adjusted</span> ({a.field}): {a.change}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

function NotAssessed({ candidate }: { candidate: NotAssessedCandidate }) {
  const processing = ["queued", "reading", "extracting"].includes(candidate.status);
  return (
    <>
      <section className="bg-surface border border-border rounded p-lg flex flex-col gap-sm">
        <div className="flex flex-wrap items-center justify-between gap-sm">
          <h2 className="font-headline text-headline-lg text-primary break-all">{candidate.fileName}</h2>
          {processing ? (
            <span className="font-label text-label-md text-action">Still processing…</span>
          ) : (
            <NotScoredBadge />
          )}
        </div>
        <p className="font-body text-body-md text-text-secondary">
          {processing
            ? "This file has not been scored yet. This page updates when it finishes."
            : `Could not be assessed: ${candidate.reason ?? "unknown reason"}. This file is not ranked and is never given a score of zero.`}
        </p>
      </section>
      <DuplicatePanel duplicates={candidate.duplicates} />
      {candidate.unusualText.length > 0 && <UnusualTextPanel flags={candidate.unusualText} />}
    </>
  );
}

export function CandidateDetailView() {
  const params = useParams<{ candidateId: string }>();
  const candidateId = params?.candidateId ?? "";
  const { batchId, error: listError, refresh } = useBatch();
  const result = usePolling(
    batchId ? `${batchId}:${candidateId}` : null,
    () => api.candidate(batchId!, candidateId),
    { intervalMs: 3000, keepPolling: (c) => ["queued", "reading", "extracting"].includes(c.status) },
  );
  const candidate = useMemo(() => (result.data ? toCandidate(result.data) : undefined), [result.data]);

  useEffect(() => {
    if (candidate?.assessed) document.title = `${candidate.name} — Candidate Detail`;
  }, [candidate]);

  let body;
  if (batchId === undefined) {
    body = listError ? <ErrorState error={listError} onRetry={refresh} /> : <LoadingState label="Loading…" />;
  } else if (batchId === null) {
    body = <NoBatchState />;
  } else if (!candidate) {
    if (result.error instanceof ApiError && result.error.status === 404) {
      body = (
        <EmptyState icon="person_off" title="Candidate not found in this batch">
          The link may belong to another batch. Choose the batch in the top bar, or go back to the ranking.
        </EmptyState>
      );
    } else if (result.error) {
      body = <ErrorState error={result.error} onRetry={result.reload} />;
    } else {
      body = <LoadingState label="Loading candidate…" />;
    }
  } else {
    body = candidate.assessed ? <Assessed candidate={candidate} /> : <NotAssessed candidate={candidate} />;
  }

  return (
    <main className="flex-1 p-lg max-w-[1160px] w-full mx-auto flex flex-col gap-lg">
      <div>
        <Link href="/ranking" className="inline-flex items-center gap-xs font-label text-label-md text-action hover:underline">
          <Icon name="arrow_back" className="text-[16px]" />
          <span>Back to Ranking</span>
        </Link>
      </div>
      {body}
    </main>
  );
}
