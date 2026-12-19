"use client";

import { useState } from "react";
import type { ChatHistoryItem, ChatMessage, ChatScope } from "@/lib/types";
import { ChatHistoryList } from "./ChatHistoryList";
import { ChatInput } from "./ChatInput";
import { ChatThread } from "./ChatMessages";
import { ChatScopeBar } from "./ChatScopeBar";
import { SuggestedQuestions } from "./SuggestedQuestions";

interface ChatViewProps {
  history: ChatHistoryItem[];
  candidates: { id: string; name: string; rank: string }[];
  suggestions: string[];
  messages: ChatMessage[];
}

export function ChatView({ history, candidates, suggestions, messages }: ChatViewProps) {
  const [activeHistoryId, setActiveHistoryId] = useState(history[0]?.id ?? "");
  const [scope, setScope] = useState<ChatScope>("batch");
  const [candidateId, setCandidateId] = useState(candidates[0]?.id ?? "");
  const [draft, setDraft] = useState("");

  return (
    <main className="flex-1 p-lg max-w-[1200px] w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-lg">
      <ChatHistoryList
        items={history}
        activeId={activeHistoryId}
        onSelect={setActiveHistoryId}
        onNewChat={() => setDraft("")}
      />

      <section className="lg:col-span-9 flex flex-col gap-md">
        <ChatScopeBar
          scope={scope}
          onScopeChange={setScope}
          candidates={candidates}
          candidateId={candidateId}
          onCandidateChange={setCandidateId}
        />
        <SuggestedQuestions questions={suggestions} onPick={setDraft} />
        <ChatThread messages={messages} />
        {/* Answers come from POST /api/batches/{id}/ask once the backend endpoint exists. */}
        <ChatInput value={draft} onChange={setDraft} onSubmit={() => setDraft("")} />
      </section>
    </main>
  );
}
