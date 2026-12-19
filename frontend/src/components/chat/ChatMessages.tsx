"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Icon } from "@/components/ui/Icon";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { toAnswer } from "@/lib/adapters";
import { api } from "@/lib/api";
import { usePolling } from "@/lib/use-polling";
import type { Answer, Claim, ClaimLabel } from "@/lib/types";
import { CitedItem } from "./CitationToggle";

const labelBadge: Record<ClaimLabel, ReactNode> = {
  Documented: (
    <StatusBadge tone="success" icon="check_circle" iconSize={14}>
      Documented
    </StatusBadge>
  ),
  Uncertain: (
    <StatusBadge tone="warning" icon="contrast" iconSize={14}>
      Uncertain
    </StatusBadge>
  ),
  "Not found in reviewed documents": (
    <StatusBadge tone="neutral" icon="remove_circle_outline" iconSize={14}>
      Not found in reviewed documents
    </StatusBadge>
  ),
};

const groupHeading: Record<ClaimLabel, { title: string; className: string }> = {
  Documented: { title: "Documented", className: "text-on-success-container" },
  Uncertain: { title: "Uncertain", className: "text-on-warning-container" },
  "Not found in reviewed documents": { title: "Not found in reviewed documents", className: "text-on-neutral-container" },
};

export function UserBubble({ question, scopeLabel }: { question: string; scopeLabel: string }) {
  return (
    <div className="bg-primary-muted/40 border border-primary/15 rounded p-md self-end max-w-[42rem]">
      <div className="font-label text-label-md text-primary mb-xs">Reviewer · {scopeLabel}</div>
      <p className="font-body text-body-md text-on-surface whitespace-pre-wrap">{question}</p>
    </div>
  );
}

function ClaimItem({ claim, showName, defaultOpen }: { claim: Claim; showName: boolean; defaultOpen?: boolean }) {
  const name =
    showName && claim.candidateName ? (
      claim.candidateId ? (
        <Link href={`/candidates/${claim.candidateId}`} className="font-label text-label-lg text-action hover:underline">
          {claim.candidateName}
        </Link>
      ) : (
        <span className="font-label text-label-lg text-on-surface">{claim.candidateName}</span>
      )
    ) : null;
  if (claim.parts.length > 0) {
    // A claim that joins several conditions: each one is shown with its own citation and quote.
    return (
      <li className="border border-border rounded-md p-md flex flex-col gap-sm">
        <div className="flex flex-wrap items-center gap-sm">
          {name}
          {labelBadge[claim.label]}
        </div>
        <ul className="flex flex-col gap-sm">
          {claim.parts.map((part, index) => (
            <li key={index} className="flex flex-col gap-xs">
              <CitedItem
                header={<p className="font-body text-body-md text-on-surface">{part.text}</p>}
                citation={part.citation}
                quote={part.excerpt}
                defaultOpen={defaultOpen && index === 0}
              >
                {null}
              </CitedItem>
            </li>
          ))}
        </ul>
        {claim.note && <p className="font-body text-body-sm text-text-secondary">{claim.note}</p>}
      </li>
    );
  }
  return (
    <li className="border border-border rounded-md p-md flex flex-col gap-xs">
      <CitedItem
        header={
          <>
            {name}
            {labelBadge[claim.label]}
          </>
        }
        citation={claim.citation}
        quote={claim.excerpt}
        defaultOpen={defaultOpen}
      >
        <p className="font-body text-body-md text-on-surface">{claim.text}</p>
        {claim.note && <p className="font-body text-body-sm text-text-secondary">{claim.note}</p>}
      </CitedItem>
    </li>
  );
}

function ClaimGroup({
  label,
  claims,
  showName,
  collapsed,
}: {
  label: ClaimLabel;
  claims: Claim[];
  showName: boolean;
  collapsed: boolean;
}) {
  // A collapsed group can hold one claim per resume; its items are rendered only once it is opened.
  const [open, setOpen] = useState(false);
  if (claims.length === 0) return null;
  const heading = groupHeading[label];
  const list = (
    <ul className="flex flex-col gap-sm">
      {claims.map((claim, index) => (
        <ClaimItem
          key={`${claim.candidateId}-${index}`}
          claim={claim}
          showName={showName}
          defaultOpen={label === "Documented" && index === 0}
        />
      ))}
    </ul>
  );
  if (collapsed) {
    return (
      <details className="flex flex-col gap-sm" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary className={`cursor-pointer select-none font-headline text-headline-sm ${heading.className}`}>
          {heading.title} ({claims.length})
        </summary>
        {open && <div className="mt-sm">{list}</div>}
      </details>
    );
  }
  return (
    <div className="flex flex-col gap-sm">
      <h3 className={`font-headline text-headline-sm ${heading.className}`}>
        {heading.title} ({claims.length})
      </h3>
      {list}
    </div>
  );
}

function AnswerBody({ answer, onClarify }: { answer: Answer; onClarify: (candidateId: string) => void }) {
  if (answer.status === "running") {
    const { done, total } = answer.progress;
    return (
      <div className="flex flex-col gap-sm" aria-live="polite">
        <div className="flex items-center gap-sm text-text-secondary">
          <Icon name="progress_activity" className="text-[18px] animate-spin" />
          <span className="font-body text-body-md tabular-nums">
            {total > 0 ? `Checking resumes — ${done} of ${total}` : "Working on the answer…"}
          </span>
        </div>
        {total > 0 && (
          <div className="w-full h-2 bg-surface-muted rounded-full overflow-hidden" role="progressbar" aria-valuenow={done} aria-valuemin={0} aria-valuemax={total} aria-label="Answer progress">
            <div className="h-full bg-action rounded-full" style={{ width: `${((done / total) * 100).toFixed(1)}%` }} />
          </div>
        )}
      </div>
    );
  }
  if (answer.status === "failed") {
    return <ErrorState title="The answer could not be completed" error={new Error(answer.error ?? "Unknown error")} />;
  }
  if (answer.kind === "refused") {
    return (
      <div className="bg-surface-subtle border border-border rounded-md px-md py-sm flex items-start gap-sm">
        <Icon name="block" className="text-[18px] text-on-neutral-container mt-xs" />
        <p className="font-body text-body-md text-on-surface">{answer.claims[0]?.text}</p>
      </div>
    );
  }
  if (answer.clarification) {
    return (
      <div className="flex flex-col gap-sm">
        <p className="font-body text-body-md text-on-surface">{answer.clarification.message}</p>
        <div className="flex flex-wrap gap-sm">
          {answer.clarification.options.map((option) => (
            <button
              key={option.candidateId}
              type="button"
              onClick={() => onClarify(option.candidateId)}
              className="px-md py-xs rounded-md bg-surface border border-border hover:border-action font-body text-body-sm text-on-surface"
            >
              {option.name ?? option.fileName} <span className="text-text-muted">({option.fileName})</span>
            </button>
          ))}
        </div>
      </div>
    );
  }

  const byLabel = (label: ClaimLabel) => answer.claims.filter((c) => c.label === label);
  const isBatch = answer.kind === "batch_facts" || answer.kind === "batch_search";
  const names = new Set(answer.claims.map((c) => c.candidateId).filter(Boolean));
  const showName = isBatch || names.size > 1;

  return (
    <>
      {answer.header && (
        <div className="bg-surface-subtle border border-border rounded-md px-md py-sm font-body text-body-md text-on-surface font-medium tabular-nums">
          {answer.header}
        </div>
      )}
      {answer.interpretation && (
        <p className="font-body text-body-sm text-text-secondary">
          <span className="font-medium">Read as:</span> {answer.interpretation}
        </p>
      )}
      {answer.summary && <p className="font-body text-body-md text-on-surface">{answer.summary}</p>}
      <ClaimGroup label="Documented" claims={byLabel("Documented")} showName={showName} collapsed={false} />
      <ClaimGroup label="Uncertain" claims={byLabel("Uncertain")} showName={showName} collapsed={isBatch} />
      <ClaimGroup
        label="Not found in reviewed documents"
        claims={byLabel("Not found in reviewed documents")}
        showName={showName}
        collapsed={isBatch}
      />
      {answer.removedClaims > 0 && (
        <p className="font-body text-body-sm text-text-muted">
          {answer.removedClaims} {answer.removedClaims === 1 ? "statement was" : "statements were"} removed because the
          resume text did not support {answer.removedClaims === 1 ? "it" : "them"}.
        </p>
      )}
      {answer.notAssessed.length > 0 && (
        <div className="bg-surface-subtle border border-border rounded-md p-md flex flex-col gap-xs">
          <h3 className="font-label text-label-md text-on-neutral-container">
            Could not be assessed ({answer.notAssessed.length}) — not searched
          </h3>
          {answer.notAssessed.map((file, index) => (
            <p key={`${file.fileName}-${index}`} className="font-body text-body-sm text-text-secondary">
              <span className="font-medium text-on-surface">{file.fileName}</span> — {file.reason}
            </p>
          ))}
        </div>
      )}
    </>
  );
}

/** One question and its answer. Polls while the backend is still working on it. */
export function AnswerTurn({
  batchId,
  answerId,
  scopeLabel,
  onClarify,
}: {
  batchId: string;
  answerId: string;
  scopeLabel: (candidateId: string | null) => string;
  onClarify: (question: string, candidateId: string) => void;
}) {
  const result = usePolling(answerId, () => api.answer(batchId, answerId), {
    intervalMs: 1500,
    keepPolling: (a) => a.status === "running",
  });
  if (!result.data) {
    return result.error ? (
      <ErrorState error={result.error} onRetry={result.reload} />
    ) : (
      <LoadingState label="Loading answer…" />
    );
  }
  const answer = toAnswer(result.data);
  return (
    <div className="flex flex-col gap-md">
      <UserBubble question={answer.question} scopeLabel={scopeLabel(answer.candidateId)} />
      <article className="bg-surface border border-border rounded p-lg flex flex-col gap-md">
        <AnswerBody answer={answer} onClarify={(id) => onClarify(answer.question, id)} />
      </article>
    </div>
  );
}
