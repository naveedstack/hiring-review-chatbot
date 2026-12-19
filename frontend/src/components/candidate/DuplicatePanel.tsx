import Link from "next/link";
import { Icon } from "@/components/ui/Icon";
import type { DuplicateMatch } from "@/lib/types";

/**
 * Other files in the batch that look like the same resume or the same person, with the reason.
 * A flag for the reviewer: every file keeps its own score and rank, and a person decides which
 * copy to use.
 */
export function DuplicatePanel({ duplicates }: { duplicates: DuplicateMatch[] }) {
  if (duplicates.length === 0) return null;
  return (
    <section className="bg-primary-muted border border-primary/25 rounded p-lg flex flex-col gap-sm">
      <div className="flex flex-wrap items-center justify-between gap-sm">
        <div className="flex items-center gap-sm text-primary">
          <Icon name="content_copy" className="text-[20px]" />
          <h3 className="font-headline text-headline-sm">Possible duplicate ({duplicates.length})</h3>
        </div>
        <span className="font-label text-label-md text-primary">Flag only — no effect on score or rank.</span>
      </div>
      <ul className="flex flex-col gap-xs font-body text-body-md text-on-surface">
        {duplicates.map((d) => (
          <li key={d.id}>
            <span className="font-medium">{d.label}:</span>{" "}
            <Link href={`/candidates/${d.id}`} className="text-action hover:underline break-all">
              {d.fileName}
            </Link>{" "}
            <span className="text-text-secondary">({d.reason})</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
