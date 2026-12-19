/** Points are always shown to two decimal places (Scoring Rules §6). */
export function formatPoints(points: number): string {
  return points.toFixed(2);
}

export function formatCitation(citation: { fileName: string; section: string; page: number }): string {
  return `${citation.fileName} · ${citation.section} · p.${citation.page}`;
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}
