import type { ReactNode } from "react";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { ChatFinding, ChatMessage } from "@/lib/types";
import { CitedItem } from "./CitationToggle";

type UserMessage = Extract<ChatMessage, { role: "user" }>;
type BatchAnswer = Extract<ChatMessage, { kind: "batch" }>;
type SingleAnswer = Extract<ChatMessage, { kind: "single" }>;

const documentedBadge = (
  <StatusBadge tone="success" icon="check_circle" iconSize={14}>
    Documented
  </StatusBadge>
);

const uncertainBadge = (
  <StatusBadge tone="warning" icon="contrast" iconSize={14}>
    Uncertain
  </StatusBadge>
);

export function UserBubble({ message }: { message: UserMessage }) {
  const scope =
    message.scope === "batch" ? "Whole batch" : `One candidate (${message.candidateName ?? "not selected"})`;
  return (
    <div className="bg-primary-muted/40 border border-primary/15 rounded p-md self-end max-w-[42rem]">
      <div className="font-label text-label-md text-primary mb-xs">Reviewer · {scope}</div>
      <p className="font-body text-body-md text-on-surface">{message.text}</p>
    </div>
  );
}

function FindingCard({
  finding,
  badge,
  defaultOpen,
  as: Tag = "div",
}: {
  finding: ChatFinding;
  badge: ReactNode;
  defaultOpen?: boolean;
  as?: "li" | "div";
}) {
  return (
    <Tag className="border border-border rounded-md p-md flex flex-col gap-xs">
      <CitedItem
        header={
          <>
            <span className="font-label text-label-lg text-on-surface">{finding.candidateName}</span>
            {badge}
          </>
        }
        citation={finding.citation}
        quote={finding.quote}
        defaultOpen={defaultOpen}
      >
        <p className="font-body text-body-md text-text-secondary">{finding.summary}</p>
      </CitedItem>
    </Tag>
  );
}

export function BatchAnswerCard({ message }: { message: BatchAnswer }) {
  return (
    <article className="bg-surface border border-border rounded p-lg flex flex-col gap-md">
      <div className="bg-surface-subtle border border-border rounded-md px-md py-sm font-body text-body-md text-on-surface font-medium">
        {message.coverage}
      </div>

      <div className="flex flex-col gap-sm">
        <h3 className="font-headline text-headline-sm text-on-success-container">
          Documented matches ({message.documented.count})
        </h3>
        <ul className="flex flex-col gap-sm">
          {message.documented.items.map((finding, index) => (
            <FindingCard
              key={finding.candidateName}
              as="li"
              finding={finding}
              badge={documentedBadge}
              defaultOpen={index === 0}
            />
          ))}
        </ul>
      </div>

      <div className="flex flex-col gap-sm">
        <h3 className="font-headline text-headline-sm text-on-warning-container">
          Uncertain ({message.uncertain.count}) — {message.uncertain.heading}
        </h3>
        {message.uncertain.items.map((finding) => (
          <FindingCard key={finding.candidateName} finding={finding} badge={uncertainBadge} />
        ))}
      </div>

      {message.unreadable.length > 0 && (
        <div className="bg-surface-subtle border border-border rounded-md p-md flex flex-col gap-xs">
          <h3 className="font-label text-label-md text-on-neutral-container">
            Could not be assessed ({message.unreadable.length})
          </h3>
          {message.unreadable.map((file) => (
            <p key={file.fileName} className="font-body text-body-sm text-text-secondary">
              <span className="font-medium text-on-surface">{file.fileName}</span> — {file.reason}
            </p>
          ))}
        </div>
      )}
    </article>
  );
}

export function SingleAnswerCard({ message }: { message: SingleAnswer }) {
  return (
    <article className="bg-surface border border-border rounded p-lg flex flex-col gap-sm">
      <CitedItem
        header={
          <>
            <span className="font-body text-body-md text-on-surface font-medium">{message.headline}</span>
            {documentedBadge}
          </>
        }
        citation={message.citation}
        quote={message.quote}
        defaultOpen
      >
        <p className="font-body text-body-md text-text-secondary">{message.summary}</p>
      </CitedItem>
      {message.notFound.length > 0 && (
        <div className="flex flex-wrap items-center gap-sm pt-xs">
          {message.notFound.map((fact) => (
            <StatusBadge key={fact} tone="neutral" icon="remove_circle_outline" iconSize={14}>
              Not found in reviewed documents: {fact}
            </StatusBadge>
          ))}
        </div>
      )}
    </article>
  );
}

export function ChatThread({ messages }: { messages: ChatMessage[] }) {
  return (
    <div className="flex flex-col gap-md">
      {messages.map((message) => {
        if (message.role === "user") return <UserBubble key={message.id} message={message} />;
        if (message.kind === "batch") return <BatchAnswerCard key={message.id} message={message} />;
        return <SingleAnswerCard key={message.id} message={message} />;
      })}
    </div>
  );
}
