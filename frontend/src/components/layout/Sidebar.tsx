"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/format";
import { navItems, type NavItem } from "@/lib/navigation";

function isActive(pathname: string, item: NavItem): boolean {
  return [item.href, ...(item.matches ?? [])].some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-[240px] shrink-0 bg-primary text-on-primary min-h-screen flex flex-col justify-between">
      <div>
        <div className="px-lg py-md border-b border-on-primary/15">
          <div className="font-label text-label-md text-primary-muted uppercase tracking-wider">Metals Distributor</div>
          <div className="font-headline text-headline-sm text-on-primary mt-xs">Hiring Review</div>
        </div>
        <nav aria-label="Primary navigation" className="p-sm flex flex-col gap-xs">
          {navItems.map((item) => {
            const active = isActive(pathname, item);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center justify-between px-md py-sm rounded-md",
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
      </div>
      <div className="p-md border-t border-on-primary/15">
        <p className="font-body text-body-sm text-primary-muted">
          Decision-support tool. Every score links to verbatim resume text.
        </p>
      </div>
    </aside>
  );
}
