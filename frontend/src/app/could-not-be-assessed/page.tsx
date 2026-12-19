import type { Metadata } from "next";
import { Icon } from "@/components/ui/Icon";
import { PageHeader } from "@/components/ui/PageHeader";
import { UnreadableTable } from "@/components/unreadable/UnreadableTable";
import { unreadableFiles } from "@/lib/mock-data";

export const metadata: Metadata = { title: "Could Not Be Assessed" };

export default function CouldNotBeAssessedPage() {
  return (
    <main className="flex-1 p-lg max-w-[1160px] w-full mx-auto flex flex-col gap-lg">
      <PageHeader
        title="Could Not Be Assessed"
        description="Files that could not be read or extracted automatically during batch processing."
      />

      <section className="bg-surface-subtle border border-border rounded p-lg flex items-start gap-md">
        <Icon name="description" className="text-[22px] text-on-neutral-container mt-xs" />
        <div>
          <h3 className="font-headline text-headline-sm text-on-surface">
            These files are not ranked and are never scored as zero.
          </h3>
          <p className="font-body text-body-md text-text-secondary mt-xs">
            An unreadable file is a technical limitation (such as a scanned image without a text layer or password
            protection) and is not a judgement about the candidate. Please open these files manually.
          </p>
        </div>
      </section>

      <UnreadableTable files={unreadableFiles} />
    </main>
  );
}
