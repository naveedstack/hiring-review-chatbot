import { TableCard } from "@/components/ui/Card";
import { formatPoints } from "@/lib/format";

interface CriterionRule {
  name: string;
  full: number;
  half: number;
  note: string;
  displayOnly?: boolean;
}

/** Point values and qualifying notes from Scoring Rules §1–§3. */
const criteria: CriterionRule[] = [
  {
    name: "Customer materials invoicing",
    full: 65,
    half: 32.5,
    note: "Issuing customer invoices for physical products, equipment, parts or materials",
  },
  {
    name: "AR follow-through",
    full: 10,
    half: 5,
    note: "Customer-account reconciliation, cash application, or collections",
  },
  {
    name: "Payroll",
    full: 25,
    half: 12.5,
    note: "Hands-on payroll processing (adjacent duties or oversight only: Maybe)",
  },
  { name: "Vendor AP", full: 0, half: 0, note: "Display only · does not affect total", displayOnly: true },
];

const th = "py-sm font-label text-label-md text-text-secondary";

export function CriteriaTable() {
  return (
    <TableCard title="1. Criteria & Point Values">
      <table className="w-full text-left border-collapse">
        <thead className="bg-surface-subtle border-b border-border">
          <tr>
            <th scope="col" className={`px-lg ${th}`}>
              Criterion
            </th>
            <th scope="col" className={`px-md ${th} text-right`}>
              Yes (Full)
            </th>
            <th scope="col" className={`px-md ${th} text-right`}>
              Maybe (Half)
            </th>
            <th scope="col" className={`px-md ${th} text-right`}>
              No
            </th>
            <th scope="col" className={`px-lg ${th}`}>
              Notes
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border text-body-md">
          {criteria.map((criterion) =>
            criterion.displayOnly ? (
              <tr key={criterion.name} className="bg-surface-subtle">
                <td className="px-lg py-sm font-medium text-text-muted">{criterion.name}</td>
                <td className="px-md py-sm text-right tabular-nums text-text-muted">{formatPoints(criterion.full)}</td>
                <td className="px-md py-sm text-right tabular-nums text-text-muted">{formatPoints(criterion.half)}</td>
                <td className="px-md py-sm text-right tabular-nums text-text-muted">{formatPoints(0)}</td>
                <td className="px-lg py-sm text-text-muted">{criterion.note}</td>
              </tr>
            ) : (
              <tr key={criterion.name}>
                <td className="px-lg py-sm font-medium text-on-surface">{criterion.name}</td>
                <td className="px-md py-sm text-right tabular-nums text-on-success-container font-medium">
                  {formatPoints(criterion.full)}
                </td>
                <td className="px-md py-sm text-right tabular-nums text-on-warning-container font-medium">
                  {formatPoints(criterion.half)}
                </td>
                <td className="px-md py-sm text-right tabular-nums text-on-neutral-container">{formatPoints(0)}</td>
                <td className="px-lg py-sm text-text-secondary">{criterion.note}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>
      <div className="px-lg py-md bg-surface-subtle border-t border-border font-body text-body-md text-on-surface">
        <strong>Score formulas:</strong> Combined AR score = Materials invoicing + AR follow-through (up to{" "}
        <strong>75.00</strong>). Total = Combined AR score + Payroll (max <strong>100.00</strong>).
      </div>
    </TableCard>
  );
}
