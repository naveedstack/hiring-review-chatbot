"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import type { CriterionEvidence } from "@/lib/types";

const fieldClass = "rounded-md border border-border bg-surface px-md py-sm font-body text-body-md text-on-surface";

/** "Correct a rating" button and its slide-over panel. Corrections never edit the extracted facts. */
export function CorrectionAction({ criteria }: { criteria: CriterionEvidence[] }) {
  const [open, setOpen] = useState(false);
  const scored = criteria.filter((criterion) => !criterion.displayOnly);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const close = () => setOpen(false);

  return (
    <>
      <Button icon="edit_note" iconClassName="text-text-secondary" onClick={() => setOpen(true)}>
        Correct a rating
      </Button>

      {open && (
        <div className="fixed inset-0 z-30 flex justify-end bg-on-surface/30" onClick={close}>
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="correction-title"
            onClick={(event) => event.stopPropagation()}
            className="w-full max-w-[28rem] bg-surface min-h-screen border-l border-border p-lg flex flex-col justify-between"
          >
            <div className="flex flex-col gap-md">
              <div className="flex items-center justify-between border-b border-border pb-md">
                <h3 id="correction-title" className="font-headline text-headline-md text-primary">
                  Correct a rating
                </h3>
                <button
                  type="button"
                  aria-label="Close panel"
                  onClick={close}
                  className="w-8 h-8 rounded-md inline-flex items-center justify-center text-text-secondary hover:bg-surface-muted"
                >
                  <Icon name="close" className="text-[20px]" />
                </button>
              </div>
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Criterion</span>
                <select className={fieldClass}>
                  {scored.map((criterion) => (
                    <option key={criterion.key}>
                      {criterion.heading} (currently {criterion.result.rating})
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">New rating</span>
                <select className={fieldClass}>
                  <option>Yes (Full points)</option>
                  <option>Maybe (Half points)</option>
                  <option>No (0.00 points)</option>
                </select>
              </label>
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Required reason</span>
                <textarea
                  rows={3}
                  required
                  placeholder="Document why this rating is being updated (e.g., confirmed during phone screen)..."
                  className={fieldClass}
                />
              </label>
            </div>
            <div className="flex items-center justify-end gap-sm border-t border-border pt-md">
              <button
                type="button"
                onClick={close}
                className="px-md py-sm rounded-md border border-border bg-surface text-on-surface font-label text-label-lg hover:bg-surface-subtle"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={close}
                className="px-md py-sm rounded-md bg-action text-on-action font-label text-label-lg hover:bg-action-hover"
              >
                Save correction
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
