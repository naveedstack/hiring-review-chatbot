"use client";

import { useRef, useState, type DragEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/format";

interface DropzoneProps {
  /** Called with the selected PDF files. Uploads go straight to FastAPI (PRD §2). */
  onFiles?: (files: File[]) => void;
}

export function Dropzone({ onFiles }: DropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function handleFiles(list: FileList | null) {
    if (!list || list.length === 0) return;
    onFiles?.(Array.from(list));
  }

  function handleDrop(event: DragEvent<HTMLElement>) {
    event.preventDefault();
    setDragging(false);
    handleFiles(event.dataTransfer.files);
  }

  return (
    <section
      aria-label="Resume PDF upload dropzone"
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "bg-surface border-2 border-dashed rounded p-xl flex flex-col items-center justify-center text-center gap-sm hover:border-action transition-colors duration-120 ease-out",
        dragging ? "border-action" : "border-quote-border",
      )}
    >
      <div className="w-12 h-12 rounded-full bg-surface-subtle border border-border flex items-center justify-center text-primary">
        <Icon name="cloud_upload" className="text-[24px]" />
      </div>
      <p className="font-headline text-headline-sm text-on-surface">
        Drop resume PDFs here or browse — upload many files at once.
      </p>
      <p className="font-body text-body-sm text-text-muted">
        Accepts multiple .pdf files. Text is extracted verbatim without OCR; unreadable files are flagged for manual
        review.
      </p>
      <div className="mt-xs">
        <Button
          gap="sm"
          icon="attach_file"
          iconClassName="text-action"
          className="focus:outline-none focus:ring-2 focus:ring-action"
          onClick={() => inputRef.current?.click()}
        >
          Browse PDF files
        </Button>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="sr-only"
          tabIndex={-1}
          onChange={(event) => {
            handleFiles(event.target.files);
            event.target.value = "";
          }}
        />
      </div>
    </section>
  );
}
