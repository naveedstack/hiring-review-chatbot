import type { ReactNode } from "react";
import { BatchProvider } from "@/lib/batch-context";
import { Footer } from "./Footer";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

/**
 * Fixed navy sidebar, top bar and persistent footer around a scrolling content area. The shell fills
 * the viewport, so a page can fill the space between the top bar and the footer (the chat pins its
 * input there) or grow and scroll. Each page renders its own <main>.
 */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <BatchProvider>
      <div className="h-dvh flex overflow-hidden">
        <Sidebar />
        <div className="flex-1 min-w-0 flex flex-col min-h-0">
          <TopBar />
          <div className="flex-1 min-h-0 overflow-y-auto flex flex-col">{children}</div>
          <Footer />
        </div>
      </div>
    </BatchProvider>
  );
}
