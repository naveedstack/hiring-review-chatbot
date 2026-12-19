interface Stat {
  label: string;
  value: number;
  labelClassName: string;
}

export function UploadStats({
  uploaded,
  assessed,
  processing,
  unreadable,
}: {
  uploaded: number;
  assessed: number;
  processing: number;
  unreadable: number;
}) {
  const stats: Stat[] = [
    { label: "Uploaded", value: uploaded, labelClassName: "text-text-secondary" },
    { label: "Assessed", value: assessed, labelClassName: "text-on-success-container" },
    { label: "Processing", value: processing, labelClassName: "text-action" },
    { label: "Could not be assessed", value: unreadable, labelClassName: "text-on-neutral-container" },
  ];

  return (
    <section aria-label="Batch summary counters" className="grid grid-cols-2 lg:grid-cols-4 gap-md">
      {stats.map((stat) => (
        <div key={stat.label} className="bg-surface border border-border rounded p-md flex flex-col gap-xs">
          <span className={`font-label text-label-md ${stat.labelClassName}`}>{stat.label}</span>
          <span className="font-score text-score-lg text-on-surface tabular-nums">{stat.value}</span>
        </div>
      ))}
    </section>
  );
}
