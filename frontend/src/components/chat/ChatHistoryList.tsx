import { cn } from "@/lib/format";
import type { ChatHistoryItem } from "@/lib/types";

export function ChatHistoryList({
  items,
  activeIds,
  onSelect,
  onNewChat,
}: {
  items: ChatHistoryItem[];
  activeIds: string[];
  onSelect: (item: ChatHistoryItem) => void;
  onNewChat: () => void;
}) {
  return (
    <aside
      aria-label="Question history"
      className="lg:col-span-3 bg-surface border border-border rounded p-md flex flex-col gap-sm h-fit lg:max-h-[calc(100vh-10rem)] lg:sticky lg:top-20 overflow-y-auto"
    >
      <div className="flex items-center justify-between">
        <h2 className="font-headline text-headline-sm text-primary">History</h2>
        <button type="button" onClick={onNewChat} className="font-label text-label-md text-action hover:underline">
          + New chat
        </button>
      </div>
      {items.length === 0 ? (
        <p className="font-body text-body-sm text-text-muted">Questions asked about this batch appear here.</p>
      ) : (
        <div className="flex flex-col gap-xs">
          {items.map((item) => {
            const active = activeIds.includes(item.id);
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "true" : undefined}
                onClick={() => onSelect(item)}
                className={cn(
                  "text-left px-md py-sm rounded-md",
                  active ? "bg-primary-muted/50 border border-primary/20" : "hover:bg-surface-subtle",
                )}
              >
                <div className={cn("font-label text-label-md line-clamp-2", active ? "text-primary" : "text-on-surface")}>
                  {item.title}
                </div>
                <div className={cn("font-body text-body-sm mt-xs", active ? "text-text-secondary" : "text-text-muted")}>
                  {item.scopeLabel} · {item.when}
                </div>
              </button>
            );
          })}
        </div>
      )}
    </aside>
  );
}
