"use client";

import { SegmentedControl } from "@/components/ui/SegmentedControl";
import type { CandidateOption, ChatScope } from "@/lib/types";

const scopeOptions: { value: ChatScope; label: string }[] = [
  { value: "batch", label: "Whole batch" },
  { value: "single", label: "One candidate" },
];

export function ChatScopeBar({
  scope,
  onScopeChange,
  candidates,
  candidateId,
  onCandidateChange,
}: {
  scope: ChatScope;
  onScopeChange: (scope: ChatScope) => void;
  candidates: CandidateOption[];
  candidateId: string;
  onCandidateChange: (id: string) => void;
}) {
  const groups = [
    { label: "Assessed candidates", options: candidates.filter((c) => c.assessed) },
    { label: "Could not be assessed", options: candidates.filter((c) => !c.assessed) },
  ];
  return (
    <div className="shrink-0 bg-surface border border-border rounded p-md flex flex-wrap items-center justify-between gap-md">
      <SegmentedControl ariaLabel="Chat scope" surface="subtle" options={scopeOptions} value={scope} onChange={onScopeChange} />
      {scope === "single" && (
        <div className="flex items-center gap-sm">
          <label htmlFor="candidate-picker" className="font-label text-label-md text-text-secondary">
            Candidate:
          </label>
          <select
            id="candidate-picker"
            value={candidateId}
            onChange={(event) => onCandidateChange(event.target.value)}
            className="rounded-md border border-border bg-surface px-md py-xs font-body text-body-md text-on-surface max-w-[22rem]"
          >
            {candidateId === "" && <option value="">Choose a candidate…</option>}
            {groups.map(
              (group) =>
                group.options.length > 0 && (
                  <optgroup key={group.label} label={group.label}>
                    {group.options.map((candidate) => (
                      <option key={candidate.id} value={candidate.id}>
                        {candidate.name} ({candidate.detail})
                      </option>
                    ))}
                  </optgroup>
                ),
            )}
          </select>
        </div>
      )}
    </div>
  );
}
