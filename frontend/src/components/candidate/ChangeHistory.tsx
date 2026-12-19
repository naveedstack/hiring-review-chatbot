import { Card } from "@/components/ui/Card";

export function ChangeHistory({ entries }: { entries: string[] }) {
  return (
    <Card className="p-lg flex flex-col gap-sm">
      <h3 className="font-headline text-headline-sm text-on-surface">Change history</h3>
      {entries.length === 0 ? (
        <p className="font-body text-body-sm text-text-muted">No manual rating corrections recorded yet for this candidate.</p>
      ) : (
        <ul className="flex flex-col gap-xs font-body text-body-sm text-text-secondary">
          {entries.map((entry, index) => (
            <li key={index}>{entry}</li>
          ))}
        </ul>
      )}
    </Card>
  );
}
