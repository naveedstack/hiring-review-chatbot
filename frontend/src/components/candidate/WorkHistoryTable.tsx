import { TableCard } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { TenureStatus, WorkHistoryEntry } from "@/lib/types";

const headers = [
  { label: "Employer", className: "px-lg" },
  { label: "Title (as written)", className: "px-md" },
  { label: "Dates (as written)", className: "px-md" },
  { label: "Calculated tenure", className: "px-md text-right" },
  { label: "Tenure status", className: "px-lg" },
];

function TenureBadge({ status }: { status: TenureStatus }) {
  switch (status) {
    case "qualifies":
      return (
        <StatusBadge tone="success" icon="check_circle" iconSize={14}>
          Qualifies (12+ months)
        </StatusBadge>
      );
    case "excluded_by_tenure":
      return (
        <StatusBadge tone="neutral" icon="remove_circle_outline" iconSize={14}>
          Excluded by tenure (under 12 months)
        </StatusBadge>
      );
    case "uncertain":
      return (
        <StatusBadge tone="warning" icon="help" iconSize={14}>
          Uncertain — may be under 12 months
        </StatusBadge>
      );
    default:
      return (
        <StatusBadge tone="warning" icon="help" iconSize={14}>
          Dates unclear
        </StatusBadge>
      );
  }
}

export function WorkHistoryTable({ entries }: { entries: WorkHistoryEntry[] }) {
  return (
    <TableCard title="Work History (as written vs. calculated tenure)">
      {entries.length === 0 ? (
        <p className="px-lg py-md font-body text-body-md text-text-muted">No dated jobs were found in this resume.</p>
      ) : (
        <table className="w-full text-left border-collapse">
          <thead className="bg-surface-subtle border-b border-border">
            <tr>
              {headers.map((header) => (
                <th
                  key={header.label}
                  scope="col"
                  className={`${header.className} py-sm font-label text-label-md text-text-secondary`}
                >
                  {header.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border text-body-md">
            {entries.map((entry, index) => (
              <tr key={index}>
                <td className="px-lg py-sm font-medium text-on-surface">{entry.employer ?? "—"}</td>
                <td className="px-md py-sm text-on-surface">{entry.title ?? "—"}</td>
                <td className="px-md py-sm text-text-secondary">{entry.datesAsWritten ?? "Not stated"}</td>
                <td className="px-md py-sm text-right tabular-nums text-on-surface whitespace-nowrap">
                  {entry.calculatedTenure}
                </td>
                <td className="px-lg py-sm">
                  <div className="flex flex-col items-start gap-xs">
                    <TenureBadge status={entry.tenureStatus} />
                    {entry.flags.length > 0 && (
                      <span className="font-body text-body-sm text-text-muted">{entry.flags.join("; ")}</span>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </TableCard>
  );
}
