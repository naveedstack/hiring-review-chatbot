import Link from "next/link";
import { Fragment } from "react";
import { GateBadge, RatingBadge, StatusBadge } from "@/components/ui/StatusBadge";
import { cn, formatPoints } from "@/lib/format";
import type { RankingGroup, RankingRow, ScoredRating } from "@/lib/types";

const groups: { key: RankingGroup; label: string; rowClass: string; labelClass: string }[] = [
  { key: "group1", label: "Group 1 — Both gates met", rowClass: "bg-primary-muted/40", labelClass: "text-primary" },
  { key: "group2", label: "Group 2 — All other candidates", rowClass: "bg-surface-muted", labelClass: "text-on-surface" },
];

const columns: { label: string; align?: "right" | "center"; muted?: boolean; note?: string }[] = [
  { label: "Rank" },
  { label: "Candidate name" },
  { label: "File name" },
  { label: "Materials invoicing" },
  { label: "AR follow-through" },
  { label: "Combined AR", align: "right" },
  { label: "Payroll" },
  { label: "Vendor AP", muted: true, note: "(0 pts · display only)" },
  { label: "Accounting degree" },
  { label: "Advanced Excel" },
  { label: "Total", align: "right" },
  { label: "Review", align: "center" },
];

const cell = "px-sm py-sm";

function ScoreCell({ score }: { score: ScoredRating }) {
  return (
    <td className={cn(cell, "whitespace-nowrap")}>
      <RatingBadge rating={score.rating}>
        {score.rating} · {formatPoints(score.points)}
      </RatingBadge>
    </td>
  );
}

function CandidateRow({ row }: { row: RankingRow }) {
  return (
    <tr className="hover:bg-surface-subtle">
      <td className={cn(cell, "tabular-nums font-semibold text-on-surface")}>{row.rank}</td>
      <td className={cn(cell, "font-medium text-action whitespace-nowrap")}>
        <Link href={`/candidates/${row.id}`} className="hover:underline">
          {row.name}
        </Link>
      </td>
      <td className={cn(cell, "text-body-sm text-text-muted whitespace-nowrap")}>{row.fileName}</td>
      <ScoreCell score={row.materialsInvoicing} />
      <ScoreCell score={row.arFollowThrough} />
      <td className={cn(cell, "text-right tabular-nums text-on-surface whitespace-nowrap")}>
        {row.combinedAr} / 75.00
      </td>
      <ScoreCell score={row.payroll} />
      <td className={cn(cell, "text-body-sm text-text-muted whitespace-nowrap")}>{row.vendorAp} (0 pts)</td>
      <td className={cn(cell, "whitespace-nowrap")}>
        <GateBadge status={row.degreeGate} />
      </td>
      <td className={cn(cell, "whitespace-nowrap")}>
        <GateBadge status={row.excelGate} />
      </td>
      <td className={cn(cell, "text-right tabular-nums font-bold text-on-surface")}>{row.total}</td>
      {row.reviewReasons.length > 0 ? (
        <td className={cn(cell, "text-center")}>
          <StatusBadge tone="warning" icon="flag" iconSize={14} labelSize="sm" title={row.reviewReasons.join("; ")}>
            Review
            {/* The title shows on hover only; screen readers get the reasons as text. */}
            <span className="sr-only">: {row.reviewReasons.join("; ")}</span>
          </StatusBadge>
        </td>
      ) : (
        <td className={cn(cell, "text-center text-text-subtle")}>—</td>
      )}
    </tr>
  );
}

export function RankingTable({ rows }: { rows: RankingRow[] }) {
  return (
    <section className="bg-surface border border-border rounded overflow-hidden">
      {/* Focusable so the table can be scrolled sideways with the arrow keys. */}
      <div role="region" aria-label="Candidate ranking table" tabIndex={0} className="overflow-x-auto max-h-[680px]">
        <table className="w-full text-left border-collapse">
          <thead className="bg-surface-subtle border-b border-border sticky top-0 z-10">
            <tr>
              {columns.map((column) => (
                <th
                  key={column.label}
                  scope="col"
                  className={cn(
                    cell,
                    "font-label text-label-md whitespace-nowrap",
                    column.muted ? "text-text-muted" : "text-text-secondary",
                    column.align === "right" && "text-right",
                    column.align === "center" && "text-center",
                  )}
                >
                  {column.label}
                  {column.note && <span className="font-normal"> {column.note}</span>}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border text-body-md">
            {groups.map((group) => {
              const groupRows = rows.filter((row) => row.group === group.key);
              if (groupRows.length === 0) return null;
              return (
                <Fragment key={group.key}>
                  <tr className={cn(group.rowClass, "border-y border-border")}>
                    <td colSpan={columns.length} className="px-md py-xs">
                      <span className={cn("font-label text-label-md", group.labelClass)}>{group.label}</span>
                    </td>
                  </tr>
                  {groupRows.map((row) => (
                    <CandidateRow key={row.id} row={row} />
                  ))}
                </Fragment>
              );
            })}
            {rows.length === 0 && (
              <tr>
                <td colSpan={columns.length} className="px-md py-lg text-center font-body text-body-md text-text-muted">
                  No candidates match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
