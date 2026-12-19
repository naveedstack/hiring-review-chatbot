/**
 * Backend responses → UI types. Renaming and grouping only: no rating, point, gate, total or
 * rank is computed here, and numbers are passed through as the strings the API sends.
 */
import type {
  ApiAnswer,
  ApiAnswerHistoryItem,
  ApiBatchSummary,
  ApiCandidate,
  ApiCriterion,
  ApiDuplicate,
  ApiEvidence,
  ApiGateResult,
  ApiRanking,
  ApiStatusFile,
  ApiUnreadable,
  ApiUnusual,
} from "./api";
import type {
  Answer,
  BatchSummary,
  CandidateDetail,
  ChatHistoryItem,
  Citation,
  CriterionEvidence,
  DuplicateMatch,
  FileStatus,
  GateEvidence,
  NotAssessedCandidate,
  RankingGroup,
  RankingRow,
  UnreadableFile,
  UnusualTextFlag,
  UploadedFile,
} from "./types";

/** Maximum points per criterion, as printed in the Scoring Rules (display only). */
const MAX_POINTS: Record<string, string> = {
  materials_invoicing: "65.00",
  ar_follow_through: "10.00",
  payroll: "25.00",
  vendor_ap: "0.00",
};

const CONSIDERED_REASONS: Record<string, string> = {
  excluded_by_tenure: "Excluded by tenure (job under 12 months)",
  tenure_uncertain: "Job length uncertain",
  not_tied_to_job: "Not tied to a dated job",
};

const UNUSUAL_LABELS: Record<string, { label: string; removed: boolean }> = {
  hidden_white_text: { label: "Hidden white text", removed: true },
  tiny_text: { label: "Tiny text", removed: true },
  off_page_text: { label: "Text outside the page", removed: true },
  transparent_text: { label: "Invisible text", removed: true },
  low_contrast_text: { label: "Text in almost the same colour as its background", removed: true },
  not_drawn_text: { label: "Text not drawn on the page (covered or cut off)", removed: true },
  instruction_reported: { label: "Instruction-like text (reported by the AI)", removed: false },
  annotation: { label: "PDF annotation", removed: true },
  metadata: { label: "PDF metadata", removed: true },
  instruction_like: { label: "Instruction-like text (visible)", removed: false },
  undecodable_text: { label: "Text that cannot be decoded", removed: false },
};

export const group = (value: 1 | 2 | null | undefined): RankingGroup | null =>
  value === 1 ? "group1" : value === 2 ? "group2" : null;

export function formatDate(iso: string, withTime = false): string {
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(iso);
  const date = new Date(dateOnly ? `${iso}T00:00:00Z` : iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("en-US", {
    month: dateOnly ? "long" : "short",
    day: "numeric",
    year: "numeric",
    ...(withTime && !dateOnly ? { hour: "numeric", minute: "2-digit" } : {}),
    ...(dateOnly ? { timeZone: "UTC" } : {}),
  });
}

export function toDuplicates(list: ApiDuplicate[] | undefined): DuplicateMatch[] {
  return (list ?? []).map((d) => ({ id: String(d.candidate_id), fileName: d.file_name, label: d.label, reason: d.reason }));
}

export function toBatchSummary(b: ApiBatchSummary): BatchSummary {
  return {
    id: b.batch_id,
    createdAt: b.created_at,
    label: formatDate(b.created_at, true),
    status: b.status,
    complete: b.complete,
    fileCount: b.total_files,
    processed: b.processed,
    assessedCount: b.assessed,
    unreadableCount: b.not_assessed,
    processingCount: b.total_files - b.processed,
    evaluationDate: formatDate(b.evaluation_date),
  };
}

function fileStatus(f: ApiStatusFile): FileStatus {
  switch (f.status) {
    case "assessed":
      return { kind: "assessed", total: f.total ?? "", group: group(f.group) ?? "group2" };
    case "not_assessed":
      return { kind: "unreadable", reason: f.reason ?? "Could not be assessed" };
    case "extracting":
      return { kind: "extracting" };
    case "reading":
      return { kind: "reading" };
    default:
      return { kind: "queued" };
  }
}

export function toUploadedFiles(files: ApiStatusFile[]): UploadedFile[] {
  return files.map((f) => ({
    id: String(f.candidate_id),
    fileName: f.file_name,
    candidateName: f.candidate_name,
    pages: f.page_count,
    status: fileStatus(f),
    unusualText: f.has_unusual_text,
    needsReview: Boolean(f.needs_review),
    duplicates: toDuplicates(f.duplicates),
  }));
}

export function toUnreadable(u: ApiUnreadable): UnreadableFile[] {
  const retryable = new Set(u.retryable);
  return u.files.map((f) => ({
    id: String(f.candidate_id),
    fileName: f.file_name,
    reason: f.reason,
    uploadedAt: f.uploaded_at ? formatDate(f.uploaded_at, true) : "—",
    retryable: retryable.has(f.candidate_id),
    duplicates: toDuplicates(f.duplicates),
  }));
}

export function toRankingRows(r: ApiRanking): RankingRow[] {
  return r.rows.map((row) => ({
    id: String(row.candidate_id),
    rank: row.rank,
    name: row.name,
    fileName: row.file_name,
    group: group(row.group) ?? "group2",
    materialsInvoicing: row.materials_invoicing,
    arFollowThrough: row.ar_follow_through,
    combinedAr: row.ar_score,
    payroll: row.payroll,
    vendorAp: row.vendor_ap.rating,
    degreeGate: row.degree_gate,
    excelGate: row.excel_gate,
    total: row.total,
    reviewReasons: row.review_reasons,
    duplicates: toDuplicates(row.duplicates),
  }));
}

function citation(fileName: string, ev: ApiEvidence | null): Citation | null {
  if (!ev || !ev.excerpt) return null;
  return { fileName, section: ev.section, page: ev.page };
}

function jobLine(ev: ApiEvidence | null): string | null {
  if (!ev || (!ev.title && !ev.employer)) return null;
  const who = [ev.title, ev.employer].filter(Boolean).join(" at ");
  const when = [ev.dates_as_written, ev.calculated_tenure ? `${ev.calculated_tenure} calculated` : null]
    .filter(Boolean)
    .join("; ");
  return when ? `${who} (${when})` : who;
}

function toCriterion(c: ApiCriterion, fileName: string): CriterionEvidence {
  const ev = c.evidence;
  return {
    key: c.criterion,
    heading: c.label,
    displayOnly: c.criterion === "vendor_ap",
    summary: c.explanation,
    result: { rating: c.rating, points: c.points },
    maxPoints: MAX_POINTS[c.criterion] ?? "",
    missingFacts: c.missing_facts,
    job:
      ev && (ev.title || ev.employer)
        ? {
            title: ev.title,
            employer: ev.employer,
            datesAsWritten: ev.dates_as_written,
            calculatedTenure: ev.calculated_tenure,
          }
        : null,
    quote: ev?.excerpt ?? null,
    citation: citation(fileName, ev),
    excluded: c.considered
      .filter((item) => item.evidence?.excerpt)
      .map((item) => ({
        text: item.evidence!.excerpt!,
        reason: CONSIDERED_REASONS[item.status] ?? item.reason,
        where: jobLine(item.evidence) ?? (item.evidence?.section ? `Section: ${item.evidence.section}` : null),
      })),
  };
}

function toGate(g: ApiGateResult | undefined, fileName: string, name: string): GateEvidence {
  if (!g) return { gate: name, status: "Unverified", reason: "Not reported", flags: [], quotes: [] };
  return {
    gate: g.gate,
    status: g.status,
    reason: g.reason,
    flags: g.flags,
    quotes: g.support
      .filter((ev): ev is ApiEvidence => Boolean(ev?.excerpt))
      .map((ev) => ({ text: ev.excerpt!, citation: { fileName, section: ev.section, page: ev.page } })),
  };
}

export function toUnusual(items: ApiUnusual[]): UnusualTextFlag[] {
  return items.map((u) => ({
    kind: u.kind,
    label: UNUSUAL_LABELS[u.kind]?.label ?? u.kind.replace(/_/g, " "),
    removed: UNUSUAL_LABELS[u.kind]?.removed ?? true,
    page: u.page,
    text: u.excerpt,
  }));
}

export function toCandidate(c: ApiCandidate): CandidateDetail | NotAssessedCandidate {
  if (!c.assessed) {
    return {
      assessed: false,
      id: String(c.candidate_id),
      fileName: c.file_name,
      status: c.status,
      reason: c.reason,
      duplicates: toDuplicates(c.duplicates),
      unusualText: toUnusual(c.unusual_text),
    };
  }
  const byKey = Object.fromEntries(c.criteria.map((x) => [x.criterion, x]));
  const gate = (name: string) => c.gates.find((g) => g.gate === name);
  const stringify = (value: unknown) => (typeof value === "string" ? value : JSON.stringify(value));
  return {
    assessed: true,
    id: String(c.candidate_id),
    name: c.name,
    nameVerified: c.name_verified,
    rank: c.rank,
    group: group(c.group),
    fileName: c.file_name,
    degreeGate: gate("Accounting degree")?.status ?? "Unverified",
    excelGate: gate("Advanced Excel")?.status ?? "Unverified",
    total: c.total,
    materialsInvoicing: byKey.materials_invoicing?.points ?? "0.00",
    arFollowThrough: byKey.ar_follow_through?.points ?? "0.00",
    combinedAr: c.ar_score,
    payroll: byKey.payroll?.points ?? "0.00",
    vendorAp: byKey.vendor_ap?.rating ?? "No",
    reviewReasons: c.review_reasons,
    duplicates: toDuplicates(c.duplicates),
    unusualText: toUnusual(c.unusual_text),
    criteria: c.criteria.map((x) => toCriterion(x, c.file_name)),
    workHistory: c.jobs.map((j) => ({
      employer: j.employer,
      title: j.title,
      datesAsWritten: j.dates_as_written,
      calculatedTenure: j.calculated_tenure,
      tenureStatus: j.tenure_status,
      flags: j.tenure_flags,
    })),
    education: toGate(gate("Accounting degree"), c.file_name, "Accounting degree"),
    excel: toGate(gate("Advanced Excel"), c.file_name, "Advanced Excel"),
    verification: {
      verifiedExact: c.verification.verified_exact,
      verifiedFuzzy: c.verification.verified_fuzzy,
      dropped: c.verification.dropped.map((d) => ({ field: d.field, reason: d.reason, value: stringify(d.value) })),
      adjustments: c.verification.adjustments.map((a) => ({
        field: a.field,
        change: a.change,
        value: stringify(a.value),
      })),
    },
  };
}

export function toAnswer(a: ApiAnswer): Answer {
  return {
    id: a.answer_id,
    question: a.question,
    candidateId: a.candidate_id === null ? null : String(a.candidate_id),
    status: a.status,
    kind: a.kind,
    progress: a.progress,
    error: a.error,
    header: a.header ?? null,
    interpretation: a.interpretation ?? null,
    summary: a.summary ?? null,
    removedClaims: a.removed_claims ?? 0,
    notAssessed: (a.not_assessed ?? []).map((n) => ({ fileName: n.file_name, reason: n.reason })),
    clarification: a.clarification
      ? {
          message: a.clarification.message,
          options: a.clarification.options.map((o) => ({
            candidateId: String(o.candidate_id),
            name: o.name,
            fileName: o.file_name,
          })),
        }
      : null,
    claims: (a.claims ?? []).map((c) => ({
      text: c.text,
      label: c.label,
      candidateId: c.candidate_id === null ? null : String(c.candidate_id),
      candidateName: c.candidate_name,
      citation: c.file_name ? { fileName: c.file_name, section: c.section, page: c.page } : null,
      excerpt: c.excerpt,
      note: c.note,
      parts: (c.citations ?? []).map((part) => ({
        text: part.text,
        citation: c.file_name ? { fileName: c.file_name, section: part.section, page: part.page } : null,
        excerpt: part.excerpt,
      })),
    })),
  };
}

export function toHistory(items: ApiAnswerHistoryItem[], names: Map<string, string>): ChatHistoryItem[] {
  return items.map((item) => {
    const cid = item.candidate_id === null ? null : String(item.candidate_id);
    return {
      id: item.answer_id,
      title: item.question,
      scopeLabel: cid ? `One candidate${names.get(cid) ? ` (${names.get(cid)})` : ""}` : "Whole batch",
      when: formatDate(item.created_at, true),
      candidateId: cid,
    };
  });
}
