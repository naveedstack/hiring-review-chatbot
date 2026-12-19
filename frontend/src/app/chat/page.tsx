import type { Metadata } from "next";
import { Suspense } from "react";
import { ChatView } from "@/components/chat/ChatView";
import { LoadingState } from "@/components/ui/States";

export const metadata: Metadata = { title: "Chat with Citations" };

/** ChatView reads ?candidate= with useSearchParams, which needs a Suspense boundary. */
export default function ChatPage() {
  return (
    <Suspense
      fallback={
        <main className="flex-1 p-lg max-w-[1200px] w-full mx-auto">
          <LoadingState label="Loading chat…" />
        </main>
      }
    >
      <ChatView />
    </Suspense>
  );
}
