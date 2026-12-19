import type { ReactNode } from "react";
import { ApiError, API_URL, isUnreachable } from "@/lib/api";
import { Button, LinkButton } from "./Button";
import { Icon } from "./Icon";

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <section
      role="status"
      aria-live="polite"
      className="bg-surface border border-border rounded p-2xl flex items-center justify-center gap-sm text-text-secondary"
    >
      <Icon name="progress_activity" className="text-[20px] animate-spin" />
      <span className="font-body text-body-md">{label}</span>
    </section>
  );
}

export function EmptyState({
  icon = "inbox",
  title,
  children,
  action,
}: {
  icon?: string;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <section className="bg-surface border border-border rounded p-2xl text-center flex flex-col items-center gap-sm">
      <Icon name={icon} className="text-[32px] text-text-subtle" />
      <h3 className="font-headline text-headline-md text-on-surface">{title}</h3>
      {children && <div className="font-body text-body-md text-text-secondary max-w-[65ch]">{children}</div>}
      {action}
    </section>
  );
}

export function errorMessage(error: unknown): string {
  if (isUnreachable(error)) {
    return `Cannot reach the API at ${API_URL}. Start the backend, or set NEXT_PUBLIC_API_URL in frontend/.env.local.`;
  }
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : "Something went wrong.";
}

export function ErrorState({
  title = "Could not load this page",
  error,
  onRetry,
}: {
  title?: string;
  error: unknown;
  onRetry?: () => void;
}) {
  return (
    <section
      role="alert"
      className="bg-mismatch-container border border-on-mismatch-container/20 rounded p-lg flex items-start justify-between gap-md"
    >
      <div className="flex items-start gap-md">
        <Icon name="error" className="text-[22px] text-on-mismatch-container mt-xs" />
        <div>
          <h3 className="font-headline text-headline-sm text-on-mismatch-container">{title}</h3>
          <p className="font-body text-body-md text-on-surface mt-xs">{errorMessage(error)}</p>
        </div>
      </div>
      {onRetry && (
        <Button icon="refresh" className="shrink-0" onClick={onRetry}>
          Try again
        </Button>
      )}
    </section>
  );
}

/** Shown on data screens when no batch has been uploaded yet. */
export function NoBatchState() {
  return (
    <EmptyState
      icon="upload_file"
      title="No batch yet"
      action={
        <LinkButton href="/upload" icon="upload_file" className="mt-sm">
          Upload resumes
        </LinkButton>
      }
    >
      Upload a folder of PDF resumes to start a review.
    </EmptyState>
  );
}
