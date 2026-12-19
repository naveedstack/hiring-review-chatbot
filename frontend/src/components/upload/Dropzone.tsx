"use client";

import { useRef, useState, type DragEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/format";

interface DropzoneProps {
  /** Called with the selected files. Uploads go straight to FastAPI (PRD §2). */
  onFiles: (files: File[]) => void;
  disabled?: boolean;
}

/**
 * From a folder, send every file except hidden system files (.DS_Store and the like). A file that is
 * not a PDF is sent too, so it is listed with its reason and never dropped silently.
 */
function filesFromFolder(list: FileList): File[] {
  return Array.from(list).filter((file) => !file.name.startsWith("."));
}

export function Dropzone({ onFiles, disabled = false }: DropzoneProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const folderRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  function send(files: File[], emptyNote: string) {
    if (disabled) return;
    if (files.length === 0) {
      setNote(emptyNote);
      return;
    }
    setNote(null);
    onFiles(files);
  }

  function handleDrop(event: DragEvent<HTMLElement>) {
    event.preventDefault();
    setDragging(false);
    // A dropped folder arrives as a directory entry, which cannot be read here; every real file is
    // sent, including an empty or non-PDF one, so that it is listed with its reason.
    const items = Array.from(event.dataTransfer.items ?? []);
    const files =
      items.length > 0
        ? items
            .filter((item) => item.kind === "file" && !item.webkitGetAsEntry?.()?.isDirectory)
            .map((item) => item.getAsFile())
            .filter((file): file is File => file !== null)
        : Array.from(event.dataTransfer.files);
    send(files, "No files were dropped. To upload a folder, use “Browse folder”.");
  }

  return (
    <section
      aria-label="Resume PDF upload dropzone"
      aria-busy={disabled}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "bg-surface border-2 border-dashed rounded p-xl flex flex-col items-center justify-center text-center gap-sm transition-colors duration-120 ease-out",
        disabled ? "opacity-60" : "hover:border-action",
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
        Accepts multiple .pdf files or a whole folder. Text is extracted verbatim without OCR; unreadable files are
        listed with a reason and never scored.
      </p>
      <div className="mt-xs flex flex-wrap items-center justify-center gap-sm">
        <Button
          gap="sm"
          icon="attach_file"
          iconClassName="text-action"
          disabled={disabled}
          className="focus:outline-none focus:ring-2 focus:ring-action disabled:cursor-not-allowed"
          onClick={() => fileRef.current?.click()}
        >
          Browse PDF files
        </Button>
        <Button
          gap="sm"
          icon="folder_open"
          iconClassName="text-action"
          disabled={disabled}
          className="focus:outline-none focus:ring-2 focus:ring-action disabled:cursor-not-allowed"
          onClick={() => folderRef.current?.click()}
        >
          Browse folder
        </Button>
        <input
          ref={fileRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(event) => {
            if (event.target.files) send(Array.from(event.target.files), "No files were selected.");
            event.target.value = "";
          }}
        />
        <input
          ref={folderRef}
          type="file"
          multiple
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          // Non-standard but supported by every current browser.
          {...{ webkitdirectory: "", directory: "" }}
          onChange={(event) => {
            if (event.target.files) send(filesFromFolder(event.target.files), "That folder has no files.");
            event.target.value = "";
          }}
        />
      </div>
      {note && (
        <p role="status" className="font-body text-body-sm text-on-warning-container">
          {note}
        </p>
      )}
    </section>
  );
}
