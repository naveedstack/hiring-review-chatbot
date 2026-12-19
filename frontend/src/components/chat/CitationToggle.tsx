"use client";

import { useId, useState, type ReactNode } from "react";
import { Icon } from "@/components/ui/Icon";
import { QuoteBlock } from "@/components/ui/QuoteBlock";
import { formatCitation } from "@/lib/format";
import type { Citation } from "@/lib/types";

/**
 * Header row with a citation chip that shows or hides the verbatim quote.
 * `children` is the content between the header and the quote (the summary line).
 * Without a quote, only the header and children are shown.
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
