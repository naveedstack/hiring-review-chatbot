import type { ReactNode } from "react";

/** Page title (headline-lg) with an optional description and right-hand actions. */
export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  const heading = (
    <div>
      <h2 className="font-headline text-headline-lg text-primary">{title}</h2>
      {description && <p className="font-body text-body-md text-text-secondary mt-xs">{description}</p>}
    </div>
  );

  if (!actions) return heading;

  return (
    <div className="flex flex-wrap items-center justify-between gap-md">
      {heading}
      {actions}
    </div>
  );
}
