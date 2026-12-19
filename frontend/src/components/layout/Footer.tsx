"use client";

import { useBatch } from "@/lib/batch-context";

export function Footer() {
  const { batchId } = useBatch();
  return (
    <footer className="shrink-0 bg-surface border-t border-border px-lg py-sm flex items-center justify-between gap-md">
      <p className="font-body text-body-sm text-text-secondary">
        Screening support only. All hiring decisions are made by people.
      </p>
      {batchId && <span className="font-body text-body-sm text-text-muted">Batch ID: {batchId}</span>}
    </footer>
  );
}
