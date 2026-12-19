"use client";

import { cn } from "@/lib/format";

interface SegmentedControlProps<T extends string> {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  ariaLabel: string;
  /** Container background; the designs use surface (Upload) and surface-subtle (Chat). */
  surface?: "surface" | "subtle";
}

export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  ariaLabel,
  surface = "surface",
}: SegmentedControlProps<T>) {
  const subtle = surface === "subtle";
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className={cn(
        "flex items-center gap-xs border border-border rounded-md p-xs",
        subtle ? "bg-surface-subtle" : "bg-surface",
      )}
    >
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={cn(
              "px-md py-xs rounded-sm font-label text-label-md",
              active
                ? "bg-primary text-on-primary"
                : cn("text-text-secondary", subtle ? "hover:bg-surface" : "hover:bg-surface-subtle"),
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
