import type { Metadata } from "next";
import { ChatView } from "@/components/chat/ChatView";
import { chatHistory, chatMessages, chatPickerCandidates, suggestedQuestions } from "@/lib/mock-data";

export const metadata: Metadata = { title: "Chat with Citations" };

export default function ChatPage() {
  return (
    <ChatView
      history={chatHistory}
      candidates={chatPickerCandidates.map(({ id, name, rank }) => ({ id, name, rank }))}
      suggestions={suggestedQuestions}
      messages={chatMessages}
    />
  );
}
