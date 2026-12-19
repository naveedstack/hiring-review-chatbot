import { TableCard } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { WorkHistoryEntry } from "@/lib/types";

const headers = [
  { label: "Employer", className: "px-lg" },
  { label: "Title (as written)", className: "px-md" },
  { label: "Dates (as written)", className: "px-md" },
  { label: "Calculated months", className: "px-md text-right" },
  { label: "Tenure status", className: "px-lg" },
];

export function WorkHistoryTable({ entries }: { entries: WorkHistoryEntry[] }) {
  return (
    <TableCard title="Work History (as written vs. calculated tenure)">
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
          {entries.map((entry) => (
            <tr key={`${entry.employer}-${entry.datesAsWritten}`}>
              <td className="px-lg py-sm font-medium text-on-surface">{entry.employer}</td>
              <td className="px-md py-sm text-on-surface">{entry.title}</td>
              <td className="px-md py-sm text-text-secondary">{entry.datesAsWritten}</td>
              <td className="px-md py-sm text-right tabular-nums text-on-surface">{entry.calculatedMonths}</td>
              <td className="px-lg py-sm">
                {entry.tenureStatus === "qualifies" ? (
                  <StatusBadge tone="success" icon="check_circle" iconSize={14}>
                    Qualifies ≥ 12 months
                  </StatusBadge>
                ) : (
                  <StatusBadge tone="neutral" icon="remove_circle_outline" iconSize={14}>
                    Excluded by tenure
                  </StatusBadge>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableCard>
  );
}
