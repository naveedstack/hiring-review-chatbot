import type { Metadata } from "next";
import { Suspense } from "react";
import { CandidateDetailView } from "@/components/candidate/CandidateDetailView";
import { LoadingState } from "@/components/ui/States";

export const metadata: Metadata = { title: "Candidate Detail" };

/** The candidate id is read on the client (useParams), so the route needs a Suspense boundary. */
export default function CandidateDetailPage() {
  return (
    <Suspense
      fallback={
        <main className="flex-1 p-lg max-w-[1160px] w-full mx-auto flex flex-col gap-lg">
          <LoadingState label="Loading candidate…" />
        </main>
      }
    >
      <CandidateDetailView />
    </Suspense>
  );
}
