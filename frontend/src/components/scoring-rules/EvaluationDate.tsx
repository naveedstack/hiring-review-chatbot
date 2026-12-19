"use client";

import { useBatch } from "@/lib/batch-context";

/** The evaluation date is a constant of the Scoring Rules; shown as text until the API confirms it. */
const RULES_EVALUATION_DATE = "December 16, 2026";

export function EvaluationDate() {
  const { summary } = useBatch();
  return <strong>{summary?.evaluationDate ?? RULES_EVALUATION_DATE}</strong>;
}
