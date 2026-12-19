"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { PageHeader } from "@/components/ui/PageHeader";
import { EmptyState, ErrorState, LoadingState, NoBatchState } from "@/components/ui/States";
import { toRankingRows } from "@/lib/adapters";
import { api } from "@/lib/api";
import { useBatch } from "@/lib/batch-context";
import { usePolling } from "@/lib/use-polling";
import { ExportButton } from "./ExportButton";
import { RankingFilters, filterRows, initialFilters } from "./RankingFilters";
import { RankingLegend } from "./RankingLegend";
import { RankingTable } from "./RankingTable";

export function RankingView() {
  const { batchId, error: listError, refresh } = useBatch();
  const [filters, setFilters] = useState(initialFilters);
  const ranking = usePolling(batchId ?? null, () => api.ranking(batchId!), {
    intervalMs: 3000,
    keepPolling: (r) => !r.complete,
  });
  const rows = useMemo(() => (ranking.data ? toRankingRows(ranking.data) : []), [ranking.data]);
  const visibleRows = useMemo(() => filterRows(rows, filters), [rows, filters]);
  const data = ranking.data;

  let body;
  if (batchId === undefined) {
    body = listError ? <ErrorState error={listError} onRetry={refresh} /> : <LoadingState label="Loading batches…" />;
  } else if (batchId === null) {
    body = <NoBatchState />;
  } else if (!data) {
    body = ranking.error ? (
      <ErrorState error={ranking.error} onRetry={ranking.reload} />
    ) : (
      <LoadingState label="Loading ranking…" />
    );
  } else if (rows.length === 0) {
    body = (
      <EmptyState icon="hourglass_top" title={data.complete ? "No candidate could be assessed" : "No candidates scored yet"}>
        {data.complete
          ? "Every file in this batch is listed under Could not be assessed."
          : "Candidates appear here as soon as their resume has been scored."}
      </EmptyState>
    );
  } else {
    body = (
      <>
        <RankingFilters value={filters} onChange={setFilters} />
        <RankingTable rows={visibleRows} />
        <RankingLegend />
      </>
    );
  }

  return (
    <main className="flex-1 p-lg w-full flex flex-col gap-md">
      <PageHeader
        title="Candidate Ranking"
        description={
          data ? (
            <span className="tabular-nums">
              {data.total_files} files reviewed: {data.assessed} assessed, {data.not_assessed} could not be assessed (
              <Link href="/could-not-be-assessed" className="text-action hover:underline font-medium">
                view list
              </Link>
              ){data.complete ? "" : ` · still processing ${data.total_files - data.assessed - data.not_assessed}`}
              {data.duplicate_files > 0 && ` · ${data.duplicate_files} files flagged as possible duplicates`}
            </span>
          ) : (
            "Group 1 (both gates met) ranks above Group 2; within each group, by total score."
          )
        }
        actions={batchId && data ? <ExportButton key={batchId} batchId={batchId} ready={data.complete} /> : undefined}
      />
      {body}
    </main>
  );
}
