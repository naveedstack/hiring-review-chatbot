import type { Metadata } from "next";
import { UploadView } from "@/components/upload/UploadView";

export const metadata: Metadata = { title: "Upload & Processing" };

export default function UploadPage() {
  return <UploadView />;
}
