import type { ReactNode } from "react";
import { BatchProvider } from "@/lib/batch-context";
import { Footer } from "./Footer";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

/** Fixed navy sidebar, sticky top bar and persistent footer. Each page renders its own <main>. */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <BatchProvider>
      <div className="min-h-screen flex">
        <Sidebar />
        <div className="flex-1 min-w-0 flex flex-col min-h-screen">
          <TopBar />
          {children}
          <Footer />
        </div>
      </div>
    </BatchProvider>
  );
}
