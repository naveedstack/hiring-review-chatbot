import { Icon } from "@/components/ui/Icon";

const items = [
  { icon: "check_circle", label: "Yes / Met (Full points)", className: "text-on-success-container" },
  { icon: "contrast", label: "Maybe / Unverified (Half points / Human review)", className: "text-on-warning-container" },
  { icon: "remove_circle_outline", label: "No (No evidence found · 0.00)", className: "text-on-neutral-container" },
  { icon: "cancel", label: "Documented mismatch (Gates only)", className: "text-on-mismatch-container" },
];

export function RankingLegend() {
  return (
    <section className="bg-surface border border-border rounded px-lg py-md flex flex-wrap items-center justify-between gap-md">
      <div className="flex flex-wrap items-center gap-md">
        {items.map((item) => (
          <span key={item.label} className={`inline-flex items-center gap-xs font-body text-body-sm ${item.className}`}>
            <Icon name={item.icon} className="text-[15px]" />
            <span>{item.label}</span>
          </span>
        ))}
      </div>
      <p className="font-body text-body-sm text-text-secondary font-medium">
        An unverified gate prompts human review — it is never an automatic rejection.
      </p>
    </section>
  );
}
