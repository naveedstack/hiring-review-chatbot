import type { Citation } from "./types";

/**
 * Points come from the API as strings with two decimals ("67.50") and are shown exactly as sent.
 * Numbers are accepted only for static display values.
 */
export function formatPoints(points: string | number): string {
  return typeof points === "string" ? points : points.toFixed(2);
}

export function formatCitation(citation: Citation): string {
  return [citation.fileName, citation.section, citation.page ? `p.${citation.page}` : null]
    .filter(Boolean)
    .join(" · ");
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}
