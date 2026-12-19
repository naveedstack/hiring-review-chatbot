"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import type { RankingRow } from "@/lib/types";
import { RankingFilters, filterRows, initialFilters } from "./RankingFilters";
import { RankingLegend } from "./RankingLegend";
import { RankingTable } from "./RankingTable";

interface RankingViewProps {
  rows: RankingRow[];
  fileCount: number;
  assessedCount: number;
  unreadableCount: number;
}

export function RankingView({ rows, fileCount, assessedCount, unreadableCount }: RankingViewProps) {
  const [filters, setFilters] = useState(initialFilters);
  const visibleRows = useMemo(() => filterRows(rows, filters), [rows, filters]);

  return (
    <main className="flex-1 p-lg w-full flex flex-col gap-md">
      <PageHeader
        title="Candidate Ranking"
        description={
          <span className="tabular-nums">
            {fileCount} files reviewed: {assessedCount} assessed, {unreadableCount} could not be assessed (
            <Link href="/could-not-be-assessed" className="text-action hover:underline font-medium">
              view list
            </Link>
            )
          </span>
        }
        actions={
          <Button
            gap="sm"
            icon="download"
            iconClassName="text-text-secondary"
            className="focus:outline-none focus:ring-2 focus:ring-action"
          >
            Export to Excel
          </Button>
        }
      />
      <RankingFilters value={filters} onChange={setFilters} />
      <RankingTable rows={visibleRows} />
      <RankingLegend />
    </main>
  );
}
