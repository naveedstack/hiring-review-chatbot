import { GateBadge } from "@/components/ui/StatusBadge";
import type { GateStatus } from "@/lib/types";

/** Gate outcomes from Scoring Rules §7 (details in docs/PRD.md §6 "Gates"). */
const definitions: { status: GateStatus; text: string }[] = [
  {
    status: "Met",
    text: "Resume documents a bachelor's degree with an explicit Accounting major or concentration (or concrete Advanced Excel techniques, such as PivotTables together with VLOOKUP/XLOOKUP/INDEX-MATCH, Power Query, or a substantiated Excel workflow).",
  },
  {
    status: "Unverified",
    text: "No degree information or an unclear major, or only a generic Excel mention such as \"Proficient in Microsoft Excel\" (or no mention). Prompts human review — never an automatic rejection.",
  },
  {
    status: "Documented mismatch",
    text: "Resume documents a degree in another field with no Accounting major or concentration, or states the candidate does not use Excel.",
  },
];

export function GateDefinitions() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-md">
      {definitions.map((definition) => (
        <div key={definition.status} className="border border-border rounded-md p-md flex flex-col gap-xs">
          <GateBadge status={definition.status} className="w-fit" />
          <p className="font-body text-body-sm text-text-secondary">{definition.text}</p>
        </div>
      ))}
    </div>
  );
}
