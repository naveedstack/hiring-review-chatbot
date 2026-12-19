"use client";

import { useId, useState, type ReactNode } from "react";
import { Icon } from "@/components/ui/Icon";
import { QuoteBlock } from "@/components/ui/QuoteBlock";
import { formatCitation } from "@/lib/format";
import type { Citation } from "@/lib/types";

/**
 * Header row with the citation (file · section · page), shown for every claim.
 * With a quote the citation is a button that shows or hides the verbatim text; without one
 * (for example "Not found", which cites all sections) it is plain text.
 * `children` is the content between the header and the quote (the summary line).
 */
export function CitedItem({
  header,
  citation,
  quote,
  defaultOpen = false,
  children,
}: {
  header: ReactNode;
  citation: Citation | null;
  quote: string | null;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const quoteId = useId();
  const hasQuote = Boolean(quote && citation);

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-sm">
        <div className="flex flex-wrap items-center gap-sm">{header}</div>
        {hasQuote && (
          <button
            type="button"
            aria-expanded={open}
            aria-controls={quoteId}
            onClick={() => setOpen((value) => !value)}
            className="inline-flex items-center gap-xs px-sm py-xs rounded-md bg-surface-subtle border border-border hover:border-action font-body text-body-sm text-action"
          >
            <Icon name="format_quote" className="text-[14px]" />
            <span>{formatCitation(citation!)}</span>
          </button>
        )}
        {!hasQuote && citation && (
          <span className="inline-flex items-center gap-xs px-sm py-xs rounded-md bg-surface-subtle border border-border font-body text-body-sm text-text-secondary">
            <Icon name="description" className="text-[14px]" />
            <span>{formatCitation(citation)}</span>
          </span>
        )}
      </div>
      {children}
      {hasQuote && (
        <QuoteBlock id={quoteId} hidden={!open} className="font-body text-body-sm text-on-surface">
          &quot;{quote}&quot;
        </QuoteBlock>
      )}
    </>
  );
}
