"use client";

import { Icon } from "@/components/ui/Icon";
import type { GateStatus, RankingGroup } from "@/lib/types";

export interface RankingFilterState {
  query: string;
  group: RankingGroup | "all";
  degree: GateStatus | "all";
  excel: GateStatus | "all";
  needsReviewOnly: boolean;
  duplicatesOnly: boolean;
}

export const initialFilters: RankingFilterState = {
  query: "",
  group: "all",
  degree: "all",
  excel: "all",
  needsReviewOnly: false,
  duplicatesOnly: false,
};

const selectClass =
  "rounded-md border border-border bg-surface px-md py-xs font-body text-body-md text-on-surface focus:border-action focus:outline-none focus-visible:ring-2 focus-visible:ring-primary";

const gateValues: GateStatus[] = ["Met", "Unverified", "Documented mismatch"];

export function RankingFilters({
  value,
  onChange,
}: {
  value: RankingFilterState;
  onChange: (value: RankingFilterState) => void;
}) {
  const set = <K extends keyof RankingFilterState>(key: K, next: RankingFilterState[K]) =>
    onChange({ ...value, [key]: next });

  return (
    <section aria-label="Filter candidates" className="bg-surface border border-border rounded p-md flex flex-wrap items-center gap-sm">
      <div className="relative flex-1 min-w-[200px]">
        <Icon
          name="search"
          className="text-[18px] text-text-subtle absolute left-md top-1/2 -translate-y-1/2 pointer-events-none"
        />
        <input
          type="search"
          aria-label="Search by candidate name"
          placeholder="Search by candidate name..."
          value={value.query}
          onChange={(event) => set("query", event.target.value)}
          className="w-full rounded-md border border-border bg-surface pl-10 pr-md py-xs font-body text-body-md text-on-surface placeholder:text-text-subtle focus:border-action focus:outline-none focus-visible:ring-2 focus-visible:ring-primary focus:ring-2 focus:ring-action/20"
        />
      </div>
      <select
        aria-label="Filter by Group"
        className={selectClass}
        value={value.group}
        onChange={(event) => set("group", event.target.value as RankingFilterState["group"])}
      >
        <option value="all">All groups</option>
        <option value="group1">Group 1 — Both gates met</option>
        <option value="group2">Group 2 — All other candidates</option>
      </select>
      <select
        aria-label="Filter by Degree gate"
        className={selectClass}
        value={value.degree}
        onChange={(event) => set("degree", event.target.value as RankingFilterState["degree"])}
      >
        <option value="all">Degree gate: All</option>
        {gateValues.map((gate) => (
          <option key={gate} value={gate}>
            Degree: {gate}
          </option>
        ))}
      </select>
      <select
        aria-label="Filter by Excel gate"
        className={selectClass}
        value={value.excel}
        onChange={(event) => set("excel", event.target.value as RankingFilterState["excel"])}
      >
        <option value="all">Excel gate: All</option>
        {gateValues.map((gate) => (
          <option key={gate} value={gate}>
            Excel: {gate}
          </option>
        ))}
      </select>
      <label className="inline-flex items-center gap-xs px-md py-xs rounded-md border border-border bg-surface-subtle cursor-pointer select-none">
        <input
          type="checkbox"
          checked={value.needsReviewOnly}
          onChange={(event) => set("needsReviewOnly", event.target.checked)}
          className="rounded-sm border-border text-action focus:ring-action"
        />
        <span className="font-label text-label-md text-on-surface">Needs review only</span>
      </label>
      <label className="inline-flex items-center gap-xs px-md py-xs rounded-md border border-border bg-surface-subtle cursor-pointer select-none">
        <input
          type="checkbox"
          checked={value.duplicatesOnly}
          onChange={(event) => set("duplicatesOnly", event.target.checked)}
          className="rounded-sm border-border text-action focus:ring-action"
        />
        <span className="font-label text-label-md text-on-surface">Possible duplicates only</span>
      </label>
    </section>
  );
}

export function filterRows<
  T extends {
    name: string;
    group: RankingGroup;
    degreeGate: GateStatus;
    excelGate: GateStatus;
    reviewReasons: string[];
    duplicates: unknown[];
  },
>(
  rows: T[],
  filters: RankingFilterState,
): T[] {
  const query = filters.query.trim().toLowerCase();
  return rows.filter(
    (row) =>
      (!query || row.name.toLowerCase().includes(query)) &&
      (filters.group === "all" || row.group === filters.group) &&
      (filters.degree === "all" || row.degreeGate === filters.degree) &&
      (filters.excel === "all" || row.excelGate === filters.excel) &&
      (!filters.needsReviewOnly || row.reviewReasons.length > 0) &&
      (!filters.duplicatesOnly || row.duplicates.length > 0),
  );
}
