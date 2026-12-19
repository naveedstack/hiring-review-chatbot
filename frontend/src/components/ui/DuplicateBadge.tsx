import type { DuplicateMatch } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

/** One line per matching file, for hover text and screen readers. */
export function duplicateSummary(duplicates: DuplicateMatch[]): string {
  return duplicates.map((d) => `${d.label}: ${d.fileName} (${d.reason})`).join("; ");
}

/**
 * Marks a file that looks like the same resume or the same person as another file in the batch.
 * The backend decides the match and lists the strongest first. A flag only: the file keeps its own
 * row, score and rank.
 */
export function DuplicateBadge({ duplicates }: { duplicates: DuplicateMatch[] }) {
  if (duplicates.length === 0) return null;
  const summary = duplicateSummary(duplicates);
  return (
    <StatusBadge tone="info" icon="content_copy" iconSize={14} labelSize="sm" title={summary}>
      {duplicates[0].label}
      {/* The title shows on hover only; screen readers get the matching files as text. */}
      <span className="sr-only">: {summary}</span>
    </StatusBadge>
  );
}
