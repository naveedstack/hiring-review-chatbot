import { cn } from "@/lib/format";
import type { ChatHistoryItem } from "@/lib/types";

export function ChatHistoryList({
  items,
  activeId,
  onSelect,
  onNewChat,
}: {
  items: ChatHistoryItem[];
  activeId: string;
  onSelect: (id: string) => void;
  onNewChat: () => void;
}) {
  return (
    <aside aria-label="Conversation history" className="lg:col-span-3 bg-surface border border-border rounded p-md flex flex-col gap-sm h-fit">
      <div className="flex items-center justify-between">
        <h2 className="font-headline text-headline-sm text-primary">History</h2>
        <button type="button" onClick={onNewChat} className="font-label text-label-md text-action hover:underline">
          + New chat
        </button>
      </div>
      <div className="flex flex-col gap-xs">
        {items.map((item) => {
          const active = item.id === activeId;
          return (
            <button
              key={item.id}
              type="button"
              aria-current={active ? "true" : undefined}
              onClick={() => onSelect(item.id)}
              className={cn(
                "text-left px-md py-sm rounded-md",
                active ? "bg-primary-muted/50 border border-primary/20" : "hover:bg-surface-subtle",
              )}
            >
              <div className={cn("font-label text-label-md", active ? "text-primary" : "text-on-surface")}>{item.title}</div>
              <div className={cn("font-body text-body-sm mt-xs", active ? "text-text-secondary" : "text-text-muted")}>
                {item.scopeLabel} · {item.when}
              </div>
            </button>
          );
        })}
      </div>
    </aside>
  );
}
