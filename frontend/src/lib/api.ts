/**
 * FastAPI client. The browser calls the backend directly (docs/FRONTEND_PLAN.md FD1).
 * Response types mirror backend/app/services/views.py and qa_service.py, snake_case as sent.
 */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** status 0 = the backend could not be reached at all. */
export function isUnreachable(error: unknown): boolean {
  return error instanceof ApiError && error.status === 0;
}

/** Sends the request and returns the response, or throws an ApiError carrying the API's own message. */
async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { cache: "no-store", ...init });
  } catch {
    throw new ApiError(`Cannot reach the API at ${API_URL}. Is the backend running?`, 0, "unreachable");
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(detail || `Request failed (${response.status})`, response.status, detail);
  }
  return response;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  return (await send(path, init)).json() as Promise<T>;
}

// --- response types ---------------------------------------------------------------------------

export type ApiRating = "Yes" | "Maybe" | "No";
export type ApiGate = "Met" | "Unverified" | "Documented mismatch";

export interface ApiBatchSummary {
  batch_id: string;
  created_at: string;
  status: string;
  complete: boolean;
  total_files: number;
  processed: number;
  assessed: number;
  not_assessed: number;
  counts: Record<string, number>;
  evaluation_date: string;
}

/**
 * Another file in the batch that looks like the same resume or the same person. A flag for the
 * reviewer only: it never changes a score or a rank. Decided by the backend.
 */
export interface ApiDuplicate {
  candidate_id: number;
  file_name: string;
  kind: "same_file" | "same_text" | "same_person" | "possible";
  label: string;
  reason: string;
}

export interface ApiStatusFile {
  candidate_id: number;
  file_name: string;
  status: "queued" | "reading" | "extracting" | "assessed" | "not_assessed";
  reason: string | null;
  page_count: number | null;
  has_unusual_text: boolean;
  candidate_name: string | null;
  total: string | null;
  group: 1 | 2 | null;
  needs_review: boolean | null;
  uploaded_at: string;
  duplicates: ApiDuplicate[];
}

export interface ApiBatchStatus extends ApiBatchSummary {
  files: ApiStatusFile[];
}

export interface ApiScored {
  rating: ApiRating;
  points: string;
}

export interface ApiRankingRow {
  rank: number;
  group: 1 | 2;
  candidate_id: number;
  name: string;
  file_name: string;
  materials_invoicing: ApiScored;
  ar_follow_through: ApiScored;
  ar_score: string;
  payroll: ApiScored;
  vendor_ap: ApiScored;
  degree_gate: ApiGate;
  excel_gate: ApiGate;
  both_gates_met: boolean;
  total: string;
  needs_review: boolean;
  review_reasons: string[];
  duplicates: ApiDuplicate[];
}

export interface ApiRanking {
  batch_id: string;
  status: string;
  complete: boolean;
  total_files: number;
  assessed: number;
  not_assessed: number;
  evaluation_date: string;
  /** Files in the batch (assessed or not) that match at least one other file. */
  duplicate_files: number;
  rows: ApiRankingRow[];
}

export interface ApiUnreadable {
  batch_id: string;
  status: string;
  complete: boolean;
  total_files: number;
  assessed: number;
  not_assessed: number;
  files: {
    candidate_id: number;
    file_name: string;
    reason: string;
    uploaded_at: string | null;
    duplicates: ApiDuplicate[];
  }[];
  retryable: number[];
}

export interface ApiEvidence {
  excerpt: string | null;
  section: string | null;
  page: number | null;
  job_index: number | null;
  employer: string | null;
  title: string | null;
  dates_as_written: string | null;
  calculated_tenure: string | null;
}

export interface ApiCriterion {
  criterion: string;
  label: string;
  rating: ApiRating;
  points: string;
  missing_facts: string[];
  explanation: string;
  evidence: ApiEvidence | null;
  considered: { status: string; would_rate: ApiRating; reason: string; evidence: ApiEvidence | null }[];
}

export interface ApiGateResult {
  gate: string;
  status: ApiGate;
  reason: string;
  support: (ApiEvidence | null)[];
  flags: string[];
}

export interface ApiUnusual {
  kind: string;
  page: number | null;
  excerpt: string;
}

export interface ApiJob {
  job_index: number;
  employer: string | null;
  title: string | null;
  dates_as_written: string | null;
  calculated_tenure: string;
  months_min: number | null;
  months_max: number | null;
  tenure_status: "qualifies" | "excluded_by_tenure" | "uncertain" | "unknown";
  tenure_flags: string[];
}

interface ApiCandidateBase {
  candidate_id: number;
  batch_id: string;
  file_name: string;
  status: string;
  unusual_text: ApiUnusual[];
  page_count: number;
  duplicates: ApiDuplicate[];
}

export interface ApiCandidateAssessed extends ApiCandidateBase {
  assessed: true;
  name: string;
  name_verified: boolean;
  family_name: string;
  rank: number | null;
  group: 1 | 2 | null;
  total: string;
  ar_score: string;
  both_gates_met: boolean;
  needs_review: boolean;
  review_reasons: string[];
  criteria: ApiCriterion[];
  gates: ApiGateResult[];
  jobs: ApiJob[];
  embedded_instructions: { excerpt: string; page: number | null }[];
  verification: {
    verified_exact: number;
    verified_fuzzy: number;
    dropped: { field: string; reason: string; value: unknown }[];
    adjustments: { field: string; change: string; value: unknown }[];
  };
}

export interface ApiCandidateNotAssessed extends ApiCandidateBase {
  assessed: false;
  reason: string | null;
}

export type ApiCandidate = ApiCandidateAssessed | ApiCandidateNotAssessed;

export interface ApiClaim {
  text: string;
  label: "Documented" | "Uncertain" | "Not found in reviewed documents";
  file_name: string | null;
  candidate_id: number | null;
  candidate_name: string | null;
  section: string | null;
  page: number | null;
  excerpt: string | null;
  note: string | null;
  /** One entry per condition when a batch claim joins several. Absent on answers stored earlier. */
  citations?: { text: string; section: string | null; page: number | null; excerpt: string | null }[];
}

export interface ApiAnswer {
  answer_id: string;
  batch_id: string;
  question: string;
  candidate_id: number | null;
  status: "running" | "done" | "failed";
  kind: string | null;
  progress: { done: number; total: number };
  error: string | null;
  claims?: ApiClaim[];
  header?: string | null;
  interpretation?: string | null;
  summary?: string | null;
  not_assessed?: { file_name: string; reason: string }[];
  removed_claims?: number;
  clarification?: { message: string; options: { candidate_id: number; name: string | null; file_name: string }[] } | null;
}

export interface ApiAnswerHistoryItem {
  answer_id: string;
  question: string;
  candidate_id: number | null;
  status: string;
  kind: string | null;
  created_at: string;
}

// --- endpoints --------------------------------------------------------------------------------

export const api = {
  health: () => request<{ status: string; llm_provider: string }>("/api/health"),
  listBatches: () => request<ApiBatchSummary[]>("/api/batches"),
  status: (batchId: string) => request<ApiBatchStatus>(`/api/batches/${batchId}/status`),
  ranking: (batchId: string) => request<ApiRanking>(`/api/batches/${batchId}/ranking`),
  unreadable: (batchId: string) => request<ApiUnreadable>(`/api/batches/${batchId}/unreadable`),
  candidate: (batchId: string, candidateId: string) =>
    request<ApiCandidate>(`/api/batches/${batchId}/candidates/${candidateId}`),
  retry: (batchId: string) =>
    request<{ batch_id: string; queued: number }>(`/api/batches/${batchId}/retry`, { method: "POST" }),
  ask: (batchId: string, question: string, candidateId: string | null) =>
    request<ApiAnswer>(`/api/batches/${batchId}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, candidate_id: candidateId === null ? null : Number(candidateId) }),
    }),
  answer: (batchId: string, answerId: string) => request<ApiAnswer>(`/api/batches/${batchId}/answers/${answerId}`),
  answers: (batchId: string) => request<ApiAnswerHistoryItem[]>(`/api/batches/${batchId}/answers`),
};

/**
 * The Excel export of a finished batch (Ranking, Evidence and Scoring Rules tabs), built by the
 * backend. The file name comes from the Content-Disposition header.
 */
export async function exportBatch(batchId: string): Promise<{ blob: Blob; fileName: string }> {
  const response = await send(`/api/batches/${batchId}/export.xlsx`);
  const named = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  return { blob: await response.blob(), fileName: named?.[1] ?? "resume-review.xlsx" };
}

/**
 * Upload with progress (fetch cannot report upload progress). Resolves with the new batch id.
 * Every file is sent; the backend lists unreadable ones with a reason rather than rejecting them.
 */
export function uploadBatch(
  files: File[],
  onProgress: (fraction: number) => void,
): Promise<{ batch_id: string; file_count: number }> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file, file.name));
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/api/batches`);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      let body: { batch_id?: string; file_count?: number; detail?: unknown } = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* not JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300 && body.batch_id) {
        resolve({ batch_id: body.batch_id, file_count: body.file_count ?? files.length });
      } else {
        const detail = typeof body.detail === "string" ? body.detail : xhr.statusText || "Upload failed";
        reject(new ApiError(detail, xhr.status, detail));
      }
    };
    xhr.onerror = () =>
      reject(new ApiError(`Cannot reach the API at ${API_URL}. Is the backend running?`, 0, "unreachable"));
    xhr.send(form);
  });
}
