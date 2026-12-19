import Link from "next/link";
import { Icon } from "@/components/ui/Icon";

export default function CandidateNotFound() {
  return (
    <main className="flex-1 p-lg max-w-[1160px] w-full mx-auto flex flex-col gap-lg">
      <div>
        <Link href="/ranking" className="inline-flex items-center gap-xs font-label text-label-md text-action hover:underline">
          <Icon name="arrow_back" className="text-[16px]" />
          <span>Back to Ranking</span>
        </Link>
      </div>
      <section className="bg-surface border border-border rounded p-2xl text-center flex flex-col items-center gap-sm">
        <Icon name="person_search" className="text-[32px] text-text-subtle" />
        <h2 className="font-headline text-headline-md text-on-surface">Candidate evidence not available</h2>
        <p className="font-body text-body-md text-text-secondary max-w-[65ch]">
          No evidence record was found for this candidate in the current batch.
        </p>
      </section>
    </main>
  );
}
