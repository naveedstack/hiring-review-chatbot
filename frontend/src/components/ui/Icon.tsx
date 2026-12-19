import { cn } from "@/lib/format";

/** Material Symbols Outlined glyph. Decorative: hidden from assistive tech. */
export function Icon({ name, className }: { name: string; className?: string }) {
  return (
    <span className={cn("material-symbols-outlined", className)} aria-hidden="true">
      {name}
    </span>
  );
}
