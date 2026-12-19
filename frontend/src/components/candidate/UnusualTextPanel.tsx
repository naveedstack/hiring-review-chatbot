import { Icon } from "@/components/ui/Icon";
import type { UnusualTextFlag } from "@/lib/types";

/**
 * Hidden or unusual resume text, shown to the reviewer exactly as found.
 * It is displayed as inert text only and was excluded from evidence by the backend.
 */
export function UnusualTextPanel({ flags }: { flags: UnusualTextFlag[] }) {
  return (
    <section className="bg-safety-container border border-on-safety-container/25 rounded p-lg flex flex-col gap-sm">
      <div className="flex items-center justify-between gap-sm">
        <div className="flex items-center gap-sm text-on-safety-container">
          <Icon name="shield" className="text-[20px]" />
          <h3 className="font-headline text-headline-sm">Unusual text detected</h3>
        </div>
        <span className="font-label text-label-md text-on-safety-container">
          Removed from evidence — not used for scoring.
        </span>
      </div>
      {flags.map((flag, index) => (
        <div key={index} className="flex flex-col gap-sm">
          <p className="font-body text-body-sm text-on-surface">
            Type: <span className="font-medium">{flag.type}</span> · Page {flag.page}
          </p>
          <blockquote className="border-l-[3px] border-on-safety-container bg-surface px-md py-sm rounded-r-md font-body text-body-md text-on-surface">
            &quot;{flag.text}&quot;
          </blockquote>
        </div>
      ))}
    </section>
  );
}
