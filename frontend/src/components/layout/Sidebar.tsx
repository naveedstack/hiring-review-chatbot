"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import { Icon } from "@/components/ui/Icon";
import { useBatch } from "@/lib/batch-context";
import { cn } from "@/lib/format";
import { navItems, type NavItem } from "@/lib/navigation";

function isActive(pathname: string | null, item: NavItem): boolean {
  if (!pathname) return false;
  return [item.href, ...(item.matches ?? [])].some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

function NavLinks({ pathname }: { pathname: string | null }) {
  const { summary } = useBatch();
  return (
    <nav aria-label="Primary navigation" className="p-sm flex flex-col gap-xs">
      {navItems(summary).map((item) => {
        const active = isActive(pathname, item);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              // The default blue focus ring is hard to see on the navy sidebar.
              "flex items-center justify-between px-md py-sm rounded-md focus-visible:outline-on-primary",
              active
                ? "bg-sidebar-hover text-on-primary"
                : "text-sidebar-text hover:bg-sidebar-hover hover:text-on-primary transition-colors duration-120 ease-out",
            )}
          >
            <span className="flex items-center gap-sm">
              <Icon name={item.icon} className="text-[18px]" />
              <span className="font-label text-label-lg">{item.label}</span>
            </span>
            {item.count !== undefined && (
              <span className="font-label text-label-sm px-sm py-xs rounded-full bg-on-primary/15 text-on-primary tabular-nums">
                {item.count}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

/** usePathname needs a Suspense boundary on dynamic routes under Cache Components. */
function ActiveNavLinks() {
  return <NavLinks pathname={usePathname()} />;
}

export function Sidebar() {
  return (
    <aside className="w-[240px] shrink-0 bg-primary text-on-primary h-full overflow-y-auto flex flex-col justify-between">
      <div>
        <div className="px-lg py-md border-b border-on-primary/15">
          <div className="font-label text-label-md text-primary-muted uppercase tracking-wider">Metals Distributor</div>
          <div className="font-headline text-headline-sm text-on-primary mt-xs">Hiring Review</div>
        </div>
        <Suspense fallback={<NavLinks pathname={null} />}>
          <ActiveNavLinks />
        </Suspense>
      </div>
      <div className="p-md border-t border-on-primary/15">
        <p className="font-body text-body-sm text-primary-muted">
          Decision-support tool. Every score links to verbatim resume text.
        </p>
      </div>
    </aside>
  );
}
