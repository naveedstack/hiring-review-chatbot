"use client";

import type { FormEvent } from "react";
import { Icon } from "@/components/ui/Icon";

export function ChatInput({
  value,
  onChange,
  onSubmit,
  disabled = false,
  placeholder,
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (question: string) => void;
  disabled?: boolean;
  placeholder: string;
}) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = value.trim();
    if (question && !disabled) onSubmit(question);
  }

  return (
    <form onSubmit={handleSubmit} className="shrink-0 bg-surface border border-border rounded p-md flex flex-col gap-xs">
      <div className="flex items-center gap-sm">
        <input
          type="text"
          aria-label="Question"
          value={value}
          maxLength={2000}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          className="flex-1 rounded-md border border-border bg-surface px-md py-sm font-body text-body-md text-on-surface placeholder:text-text-subtle focus:border-action focus:outline-none focus:ring-2 focus:ring-action/20"
        />
        <button
          type="submit"
          disabled={disabled || !value.trim()}
          className="inline-flex items-center gap-xs px-md py-sm rounded-md bg-action text-on-action hover:bg-action-hover disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <span className="font-label text-label-lg">Ask</span>
          <Icon name="send" className="text-[18px]" />
        </button>
      </div>
      <p className="font-body text-body-sm text-text-muted">
        Answers quote the resumes and cannot change scores or rankings. Personal details (age, gender, nationality and
        similar) are not answered.
      </p>
    </form>
  );
}
