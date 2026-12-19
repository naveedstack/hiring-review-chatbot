import type { Metadata } from "next";
import { RankingView } from "@/components/ranking/RankingView";
import { batchSummary, rankingRows } from "@/lib/mock-data";

export const metadata: Metadata = { title: "Ranking Table" };

export default function RankingPage() {
  return (
    <RankingView
      rows={rankingRows}
      fileCount={batchSummary.fileCount}
      assessedCount={batchSummary.assessedCount}
      unreadableCount={batchSummary.unreadableCount}
    />
  );
}
