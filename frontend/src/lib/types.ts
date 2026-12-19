/**
 * UI types. They mirror what the FastAPI endpoints in docs/PRD.md §11 will return.
 * Every rating, point, gate, total and rank is computed by the backend; the UI only displays it.
 */

export type Rating = "Yes" | "Maybe" | "No";

export type GateStatus = "Met" | "Unverified" | "Documented mismatch";

export type RankingGroup = "group1" | "group2";

/** A rating together with the points the backend awarded for it. */
export interface ScoredRating {
  rating: Rating;
  points: number;
}

export interface BatchSummary {
  id: string;
  label: string;
  fileCount: number;
  assessedCount: number;
  processingCount: number;
  unreadableCount: number;
  doneCount: number;
  evaluationDate: string;
}

export type FileStatus =
  | { kind: "assessed"; total: number }
  | { kind: "extracting" }
  | { kind: "reading" }
  | { kind: "queued" }
  | { kind: "unreadable" };

export interface UploadedFile {
  fileName: string;
  pages: number;
  status: FileStatus;
  note: string;
  unusualText?: boolean;
}

export interface UnreadableFile {
  fileName: string;
  reason: string;
  uploadedAt: string;
}

export interface RankingRow {
  id: string;
  rank: string;
  name: string;
  fileName: string;
  group: RankingGroup;
  materialsInvoicing: ScoredRating;
  arFollowThrough: ScoredRating;
  combinedAr: number;
  payroll: ScoredRating;
  vendorAp: Rating;
  degreeGate: GateStatus;
  excelGate: GateStatus;
  total: number;
  /** Empty when no human review is needed. */
  reviewReasons: string[];
}

export interface Citation {
  fileName: string;
  section: string;
  page: number;
}

export interface JobContext {
  title: string;
  employer: string;
  datesAsWritten: string;
  calculatedMonths: number;
}

export interface ExcludedEvidence {
  text: string;
  reason: string;
}

export interface CriterionEvidence {
  key: string;
  heading: string;
  displayOnly?: boolean;
  summary: string;
  result: ScoredRating;
  maxPoints: number;
  missingFact?: string;
  job?: JobContext;
  quote: string;
  citation: Citation;
  verified: boolean;
  excluded: ExcludedEvidence[];
}

export type TenureStatus = "qualifies" | "excluded";

export interface WorkHistoryEntry {
  employer: string;
  title: string;
  datesAsWritten: string;
  calculatedMonths: number;
  tenureStatus: TenureStatus;
}

export interface UnusualTextFlag {
  type: string;
  page: number;
  text: string;
}

export interface GateEvidence {
  status: GateStatus;
  statement?: string;
  quote?: string;
  citation?: Citation;
  reasoning: string;
}

export interface CandidateDetail {
  id: string;
  name: string;
  rank: string;
  group: RankingGroup;
  fileName: string;
  degreeGate: GateStatus;
  excelGate: GateStatus;
  total: number;
  materialsInvoicing: number;
  arFollowThrough: number;
  combinedAr: number;
  payroll: number;
  vendorAp: Rating;
  reviewReasons: string[];
  unusualText: UnusualTextFlag[];
  criteria: CriterionEvidence[];
  workHistory: WorkHistoryEntry[];
  education: GateEvidence;
  excel: GateEvidence;
  corrections: string[];
}

export type ChatScope = "batch" | "single";

export interface ChatHistoryItem {
  id: string;
  title: string;
  scopeLabel: string;
  when: string;
}

export interface ChatFinding {
  candidateName: string;
  summary: string;
  quote: string;
  citation: Citation;
}

export type ChatMessage =
  | { id: string; role: "user"; scope: ChatScope; candidateName?: string; text: string }
  | {
      id: string;
      role: "assistant";
      kind: "batch";
      coverage: string;
      documented: { count: number; items: ChatFinding[] };
      uncertain: { count: number; heading: string; items: ChatFinding[] };
      unreadable: { fileName: string; reason: string }[];
    }
  | {
      id: string;
      role: "assistant";
      kind: "single";
      headline: string;
      summary: string;
      quote: string;
      citation: Citation;
      notFound: string[];
    };
