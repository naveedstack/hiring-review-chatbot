import type { ReactNode } from "react";
import { cn } from "@/lib/format";

/** Verbatim resume text: 3px left rule on a subtle surface. Quotes are shown exactly as extracted. */
export function QuoteBlock({
  children,
  className,
  id,
  hidden,
}: {
  children: ReactNode;
  className?: string;
  id?: string;
  hidden?: boolean;
}) {
  return (
    <blockquote
      id={id}
      hidden={hidden}
      className={cn("border-l-[3px] border-quote-border bg-surface-subtle px-md py-sm rounded-r-md", className)}
    >
      {children}
    </blockquote>
  );
}
