import type { GateStatus, Rating } from "./types";

/**
 * Semantic tones from the design system. Status is never shown by color alone:
 * every badge pairs a tone with an icon and a text label.
 */
export type Tone = "success" | "warning" | "neutral" | "mismatch" | "safety" | "info";

export const toneClasses: Record<Tone, string> = {
  success: "bg-success-container text-on-success-container",
  warning: "bg-warning-container text-on-warning-container",
  neutral: "bg-neutral-container text-on-neutral-container",
  mismatch: "bg-mismatch-container text-on-mismatch-container",
  safety: "bg-safety-container text-on-safety-container",
  info: "bg-primary-muted text-primary",
};

export interface StatusStyle {
  tone: Tone;
  icon: string;
}

export const ratingStyle: Record<Rating, StatusStyle> = {
  Yes: { tone: "success", icon: "check_circle" },
  Maybe: { tone: "warning", icon: "contrast" },
  No: { tone: "neutral", icon: "remove_circle_outline" },
};

export const gateStyle: Record<GateStatus, StatusStyle> = {
  Met: { tone: "success", icon: "check_circle" },
  Unverified: { tone: "warning", icon: "warning" },
  "Documented mismatch": { tone: "mismatch", icon: "cancel" },
};
