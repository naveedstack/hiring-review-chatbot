import { StatusBadge } from "@/components/ui/StatusBadge";

/** Unreadable files are never scored as zero (Scoring Rules §9). */
export function NotScoredBadge() {
  return (
    <StatusBadge tone="neutral" icon="remove_circle_outline">
      Not scored — needs manual review
    </StatusBadge>
  );
}
