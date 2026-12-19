import type { ReactNode } from "react";
import { cn } from "@/lib/format";
import { gateStyle, ratingStyle, toneClasses, type Tone } from "@/lib/status";
import type { GateStatus, Rating } from "@/lib/types";
import { Icon } from "./Icon";

interface StatusBadgeProps {
  tone: Tone;
  icon: string;
  children: ReactNode;
  /** Icon size in px; the designs use 14 in dense tables and 15 elsewhere. */
  iconSize?: 14 | 15;
  labelSize?: "md" | "sm";
  numeric?: boolean;
  title?: string;
  className?: string;
}

/** Tint + icon + text label. Never color alone (design system: Colors). */
export function StatusBadge({
  tone,
  icon,
  children,
  iconSize = 15,
  labelSize = "md",
  numeric = false,
  title,
  className,
}: StatusBadgeProps) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-xs px-sm py-xs rounded-md",
        toneClasses[tone],
        numeric && "tabular-nums",
        className,
      )}
    >
      <Icon name={icon} className={iconSize === 14 ? "text-[14px]" : "text-[15px]"} />
      <span className={cn("font-label", labelSize === "md" ? "text-label-md" : "text-label-sm")}>{children}</span>
    </span>
  );
}

export function RatingBadge({
  rating,
  children,
  iconSize = 14,
}: {
  rating: Rating;
  children: ReactNode;
  iconSize?: 14 | 15;
}) {
  const style = ratingStyle[rating];
  return (
    <StatusBadge tone={style.tone} icon={style.icon} iconSize={iconSize} numeric>
      {children}
    </StatusBadge>
  );
}

export function GateBadge({
  status,
  label,
  iconSize = 14,
  className,
}: {
  status: GateStatus;
  label?: string;
  iconSize?: 14 | 15;
  className?: string;
}) {
  const style = gateStyle[status];
  return (
    <StatusBadge tone={style.tone} icon={style.icon} iconSize={iconSize} className={className}>
      {label ?? status}
    </StatusBadge>
  );
}
