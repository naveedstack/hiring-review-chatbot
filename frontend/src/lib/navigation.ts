import type { BatchSummary } from "./types";

export interface NavItem {
  href: string;
  label: string;
  icon: string;
  count?: number;
  /** Extra path prefixes that keep this item highlighted (e.g. candidate detail under Ranking). */
  matches?: string[];
}

export function navItems(summary: BatchSummary | undefined): NavItem[] {
  return [
    { href: "/upload", label: "Upload", icon: "upload_file" },
    { href: "/ranking", label: "Ranking", icon: "leaderboard", count: summary?.assessedCount, matches: ["/candidates"] },
    { href: "/chat", label: "Chat", icon: "forum" },
    {
      href: "/could-not-be-assessed",
      label: "Could not be assessed",
      icon: "description",
      count: summary?.unreadableCount,
    },
    { href: "/scoring-rules", label: "Scoring rules", icon: "rule" },
  ];
}
