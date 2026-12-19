import type { ReactNode } from "react";
import { Card } from "@/components/ui/Card";

export function RuleSection({ title, children, gap = "sm" }: { title: string; children: ReactNode; gap?: "sm" | "md" }) {
  return (
    <Card className={`p-lg flex flex-col ${gap === "sm" ? "gap-sm" : "gap-md"}`}>
      <h3 className="font-headline text-headline-sm text-on-surface">{title}</h3>
      {children}
    </Card>
  );
}
