import { batchSummary } from "@/lib/mock-data";

export function Footer() {
  return (
    <footer className="bg-surface border-t border-border px-lg py-sm flex items-center justify-between gap-md">
      <p className="font-body text-body-sm text-text-secondary">
        Screening support only. All hiring decisions are made by people.
      </p>
      <span className="font-body text-body-sm text-text-muted">Batch ID: {batchSummary.id}</span>
    </footer>
  );
}
