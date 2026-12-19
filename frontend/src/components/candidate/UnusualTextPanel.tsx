import { Icon } from "@/components/ui/Icon";
import type { UnusualTextFlag } from "@/lib/types";

/**
 * Hidden or instruction-like resume text, shown to the reviewer exactly as found, as inert text.
 * Hidden text was removed before extraction. Visible instruction-like text stayed in the resume
 * text as data: it was never followed and cannot change any score.
 */
export function UnusualTextPanel({ flags }: { flags: UnusualTextFlag[] }) {
  const anyRemoved = flags.some((f) => f.removed);
  const anyVisible = flags.some((f) => !f.removed);
  return (
    <section className="bg-safety-container border border-on-safety-container/25 rounded p-lg flex flex-col gap-sm">
      <div className="flex flex-wrap items-center justify-between gap-sm">
        <div className="flex items-center gap-sm text-on-safety-container">
          <Icon name="shield" className="text-[20px]" />
          <h3 className="font-headline text-headline-sm">Unusual text detected ({flags.length})</h3>
        </div>
        <span className="font-label text-label-md text-on-safety-container">Never followed — no effect on scoring.</span>
      </div>
      <p className="font-body text-body-sm text-on-surface">
        {anyRemoved && "Hidden text was removed before facts were extracted. "}
        {anyVisible && "Visible text that reads like an instruction was treated as ordinary resume content and ignored as an instruction."}
      </p>
      {flags.map((flag, index) => (
        <div key={index} className="flex flex-col gap-xs">
          <p className="font-body text-body-sm text-on-surface">
            <span className="font-medium">{flag.label}</span>
            {flag.page !== null && <> · Page {flag.page}</>}
            {flag.removed ? " · removed from evidence" : " · visible on the page"}
          </p>
          <blockquote className="border-l-[3px] border-on-safety-container bg-surface px-md py-sm rounded-r-md font-body text-body-md text-on-surface break-words">
            &quot;{flag.text}&quot;
          </blockquote>
        </div>
      ))}
    </section>
  );
}
