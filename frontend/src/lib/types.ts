/**
 * UI types. Built from the FastAPI responses by src/lib/adapters.ts.
 * Every rating, point, gate, total and rank is computed by the backend; the UI only displays it.
 * Points and totals are strings exactly as the API sends them ("67.50"): never re-rounded here.
 */

export type Rating = "Yes" | "Maybe" | "No";

export type GateStatus = "Met" | "Unverified" | "Documented mismatch";

export type RankingGroup = "group1" | "group2";

/** A rating together with the points the backend awarded for it. */
export interface ScoredRating {
  rating: Rating;
  points: string;
}

export interface BatchSummary {
  id: string;
  createdAt: string;
  label: string;
  status: string;
  complete: boolean;
  fileCount: number;
  processed: number;
  assessedCount: number;
  unreadableCount: number;
  processingCount: number;
  evaluationDate: string;
}

export type FileStatus =
  | { kind: "assessed"; total: string; group: RankingGroup }
  | { kind: "extracting" }
  | { kind: "reading" }
  | { kind: "queued" }
  | { kind: "unreadable"; reason: string };

/** Another file in the batch that looks like the same resume or person. A flag only; never affects scoring. */
export interface DuplicateMatch {
  id: string;
  fileName: string;
  label: string;
  reason: string;
}

export interface UploadedFile {
  id: string;
  fileName: string;
  candidateName: string | null;
  pages: number | null;
  status: FileStatus;
  unusualText: boolean;
  needsReview: boolean;
  duplicates: DuplicateMatch[];
}

export interface UnreadableFile {
  id: string;
  fileName: string;
  reason: string;
  uploadedAt: string;
  retryable: boolean;
  duplicates: DuplicateMatch[];
}

export interface RankingRow {
  id: string;
  rank: number;
  name: string;
  fileName: string;
  group: RankingGroup;
  materialsInvoicing: ScoredRating;
  arFollowThrough: ScoredRating;
  combinedAr: string;
  payroll: ScoredRating;
  vendorAp: Rating;
  degreeGate: GateStatus;
  excelGate: GateStatus;
  total: string;
  /** Empty when no human review is needed. */
  reviewReasons: string[];
  duplicates: DuplicateMatch[];
}

export interface Citation {
  fileName: string;
  section: string | null;
  page: number | null;
}

export interface JobContext {
  title: string | null;
  employer: string | null;
  datesAsWritten: string | null;
  calculatedTenure: string | null;
}

export interface ExcludedEvidence {
  text: string;
  reason: string;
  where: string | null;
}

export interface CriterionEvidence {
  key: string;
  heading: string;
  displayOnly: boolean;
  summary: string;
  result: ScoredRating;
  maxPoints: string;
  missingFacts: string[];
  job: JobContext | null;
  quote: string | null;
  citation: Citation | null;
  excluded: ExcludedEvidence[];
}

export type TenureStatus = "qualifies" | "excluded_by_tenure" | "uncertain" | "unknown";

export interface WorkHistoryEntry {
  employer: string | null;
  title: string | null;
  datesAsWritten: string | null;
  calculatedTenure: string;
  tenureStatus: TenureStatus;
  flags: string[];
}

export interface UnusualTextFlag {
  kind: string;
  label: string;
  /** Hidden text was removed from the evidence; visible instruction-like text stays but is flagged. */
  removed: boolean;
  page: number | null;
  text: string;
}

export interface GateEvidence {
  gate: string;
  status: GateStatus;
  reason: string;
  flags: string[];
  quotes: { text: string; citation: Citation }[];
}

export interface VerificationSummary {
  verifiedExact: number;
  verifiedFuzzy: number;
  dropped: { field: string; reason: string; value: string }[];
  adjustments: { field: string; change: string; value: string }[];
}

export interface CandidateDetail {
  assessed: true;
  id: string;
  name: string;
  nameVerified: boolean;
  rank: number | null;
  group: RankingGroup | null;
  fileName: string;
  degreeGate: GateStatus;
  excelGate: GateStatus;
  total: string;
  materialsInvoicing: string;
  arFollowThrough: string;
  combinedAr: string;
  payroll: string;
  vendorAp: Rating;
  reviewReasons: string[];
  duplicates: DuplicateMatch[];
  unusualText: UnusualTextFlag[];
  criteria: CriterionEvidence[];
  workHistory: WorkHistoryEntry[];
  education: GateEvidence;
  excel: GateEvidence;
  verification: VerificationSummary;
}

export interface NotAssessedCandidate {
  assessed: false;
  id: string;
  fileName: string;
  status: string;
  reason: string | null;
  duplicates: DuplicateMatch[];
  unusualText: UnusualTextFlag[];
}

export type ChatScope = "batch" | "single";

export type ClaimLabel = "Documented" | "Uncertain" | "Not found in reviewed documents";

export interface Claim {
  text: string;
  label: ClaimLabel;
  candidateId: string | null;
  candidateName: string | null;
  citation: Citation | null;
  excerpt: string | null;
  note: string | null;
  /** When a claim joins several conditions, each one with its own citation and quote. */
  parts: { text: string; citation: Citation | null; excerpt: string | null }[];
}

export interface Answer {
  id: string;
  question: string;
  candidateId: string | null;
  status: "running" | "done" | "failed";
  kind: string | null;
  progress: { done: number; total: number };
  error: string | null;
  header: string | null;
  interpretation: string | null;
  summary: string | null;
  claims: Claim[];
  removedClaims: number;
  notAssessed: { fileName: string; reason: string }[];
  clarification: { message: string; options: { candidateId: string; name: string | null; fileName: string }[] } | null;
}

export interface ChatHistoryItem {
  id: string;
  title: string;
  scopeLabel: string;
  when: string;
  candidateId: string | null;
}

export interface CandidateOption {
  id: string;
  /** Candidate name as written, or the file name when the file could not be assessed. */
  name: string;
  detail: string;
  assessed: boolean;
}
