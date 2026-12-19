"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { ErrorState, errorMessage, LoadingState, NoBatchState } from "@/components/ui/States";
import { toHistory } from "@/lib/adapters";
import { api } from "@/lib/api";
import { useBatch } from "@/lib/batch-context";
import { usePolling } from "@/lib/use-polling";
import type { CandidateOption, ChatHistoryItem, ChatScope } from "@/lib/types";
import { ChatHistoryList } from "./ChatHistoryList";
import { ChatInput } from "./ChatInput";
import { AnswerTurn } from "./ChatMessages";
import { ChatScopeBar } from "./ChatScopeBar";
import { SuggestedQuestions } from "./SuggestedQuestions";

const suggestions: Record<ChatScope, string[]> = {
  batch: [
    "Who has at least 12 months issuing customer invoices for physical products?",
    "Who has used SAP?",
    "Who meets both gates?",
  ],
  single: [
    "What did this candidate do in their current or most recent job, and when?",
    "What evidence is there of collections or AR follow-up?",
    "Which accounting software has this candidate used?",
  ],
};

export function ChatView() {
  const params = useSearchParams();
  const requested = params.get("candidate");
  const { batchId, summary, error: listError, refresh } = useBatch();

  const [scope, setScope] = useState<ChatScope>(requested ? "single" : "batch");
  const [candidateId, setCandidateId] = useState(requested ?? "");
  const [draft, setDraft] = useState("");
  const [thread, setThread] = useState<string[]>([]);
  const [sending, setSending] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // A new batch starts a new conversation.
  const [threadBatch, setThreadBatch] = useState(batchId);
  if (threadBatch !== batchId) {
    setThreadBatch(batchId);
    setThread([]);
    setAskError(null);
  }

  // Candidate list for the picker: ranked candidates first, then files that could not be assessed
  // (asking about one of those answers with the reason it could not be read, never a score).
  const status = usePolling(batchId ?? null, () => api.status(batchId!), {
    intervalMs: 5000,
    keepPolling: (s) => !s.complete,
  });
  const ranking = usePolling(batchId && status.data?.complete ? `${batchId}:ranking` : null, () => api.ranking(batchId!));
  const candidates = useMemo<CandidateOption[]>(() => {
    const files = status.data?.files ?? [];
    const assessed = ranking.data
      ? ranking.data.rows.map((r) => ({ id: String(r.candidate_id), name: r.name, detail: `Rank ${r.rank}`, assessed: true }))
      : files
          .filter((f) => f.status === "assessed" && f.candidate_name)
          .map((f) => ({ id: String(f.candidate_id), name: f.candidate_name!, detail: f.file_name, assessed: true }));
    const notAssessed = files
      .filter((f) => f.status === "not_assessed")
      .map((f) => ({ id: String(f.candidate_id), name: f.file_name, detail: "could not be assessed", assessed: false }));
    return [...assessed, ...notAssessed];
  }, [ranking.data, status.data]);
  const names = useMemo(() => new Map(candidates.map((c) => [c.id, c.name])), [candidates]);

  const history = usePolling(batchId ? `${batchId}:answers` : null, () => api.answers(batchId!));
  const historyItems = useMemo(() => (history.data ? toHistory(history.data, names) : []), [history.data, names]);

  // Bring a new question into view inside the message area.
  useEffect(() => {
    const el = scrollRef.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [thread.length]);

  const scopeLabel = (cid: string | null) =>
    cid ? `One candidate (${names.get(cid) ?? `#${cid}`})` : "Whole batch";

  async function ask(question: string, forCandidate: string | null) {
    if (!batchId) return;
    setSending(true);
    setAskError(null);
    try {
      const answer = await api.ask(batchId, question, forCandidate);
      setThread((t) => [...t, answer.answer_id]);
      setDraft("");
      history.reload();
    } catch (error) {
      setAskError(errorMessage(error));
    } finally {
      setSending(false);
    }
  }

  function submit(question: string) {
    if (scope === "single" && !candidateId) {
      setAskError("Choose a candidate first, or switch to Whole batch.");
      return;
    }
    void ask(question, scope === "single" ? candidateId : null);
  }

  function openHistory(item: ChatHistoryItem) {
    setThread([item.id]);
    setAskError(null);
    if (item.candidateId) {
      setScope("single");
      setCandidateId(item.candidateId);
    } else {
      setScope("batch");
    }
  }

  if (batchId === undefined) {
    return (
      <main className="flex-1 p-lg max-w-[1200px] w-full mx-auto">
        {listError ? <ErrorState error={listError} onRetry={refresh} /> : <LoadingState label="Loading batches…" />}
      </main>
    );
  }
  if (batchId === null) {
    return (
      <main className="flex-1 p-lg max-w-[1200px] w-full mx-auto">
        <NoBatchState />
      </main>
    );
  }

  const batchBusy = scope === "batch" && summary !== undefined && !summary.complete;

  return (
    // Fills the space between the top bar and the footer: the scope bar and the input stay put and
    // only the messages scroll.
    <main className="flex-1 min-h-0 p-lg max-w-[1200px] w-full mx-auto flex flex-col gap-lg lg:grid lg:grid-cols-12 lg:grid-rows-[minmax(0,1fr)]">
      <ChatHistoryList
        items={historyItems}
        activeIds={thread}
        onSelect={openHistory}
        onNewChat={() => {
          setThread([]);
          setDraft("");
          setAskError(null);
        }}
      />

      <section className="lg:col-span-9 flex-1 min-h-0 flex flex-col gap-md">
        <ChatScopeBar
          scope={scope}
          onScopeChange={setScope}
          candidates={candidates}
          candidateId={candidateId}
          onCandidateChange={setCandidateId}
        />
        <div
          ref={scrollRef}
          aria-label="Conversation"
          className="flex-1 min-h-0 overflow-y-auto flex flex-col gap-md pr-xs"
        >
          {thread.length === 0 && <SuggestedQuestions questions={suggestions[scope]} onPick={setDraft} />}
          {thread.map((answerId) => (
            <AnswerTurn
              key={answerId}
              batchId={batchId}
              answerId={answerId}
              scopeLabel={scopeLabel}
              onClarify={(question, cid) => void ask(question, cid)}
            />
          ))}
        </div>
        {batchBusy && (
          <p className="shrink-0 font-body text-body-sm text-on-warning-container bg-warning-container rounded-md px-md py-sm">
            The batch is still processing ({summary!.processed} of {summary!.fileCount} done). Whole-batch questions
            need every resume; questions about one candidate work now.
          </p>
        )}
        {askError && (
          <p role="alert" className="shrink-0 font-body text-body-sm text-on-mismatch-container bg-mismatch-container rounded-md px-md py-sm">
            {askError}
          </p>
        )}
        <ChatInput
          value={draft}
          onChange={setDraft}
          onSubmit={submit}
          disabled={sending || batchBusy}
          placeholder={
            scope === "batch" ? "Ask a question about the whole batch…" : "Ask a question about this candidate…"
          }
        />
      </section>
    </main>
  );
}
