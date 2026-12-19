import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/format";

/** White bordered surface (8px radius). Padding and layout come from className. */
export function Card({ className, children, ...rest }: HTMLAttributes<HTMLElement> & { children: ReactNode }) {
  return (
    <section className={cn("bg-surface border border-border rounded", className)} {...rest}>
      {children}
    </section>
  );
}

/** Card holding a table, with an optional title bar. */
export function TableCard({
  title,
  aside,
  children,
}: {
  title?: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card className="overflow-hidden">
      {title && (
        <div className="px-lg py-md border-b border-border flex items-center justify-between">
          <h3 className="font-headline text-headline-sm text-on-surface">{title}</h3>
          {aside}
        </div>
      )}
      <div className="overflow-x-auto">{children}</div>
    </Card>
  );
}
