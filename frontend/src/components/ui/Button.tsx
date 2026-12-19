import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/format";
import { Icon } from "./Icon";

type Variant = "primary" | "secondary";

const base = "inline-flex items-center px-md py-sm rounded-md";

const variants: Record<Variant, string> = {
  primary: "bg-action text-on-action hover:bg-action-hover",
  secondary: "bg-surface text-on-surface border border-border hover:bg-surface-subtle",
};

interface ContentProps {
  icon?: string;
  /** Icon placed after the label instead of before it. */
  trailingIcon?: string;
  iconClassName?: string;
  children: ReactNode;
}

function Content({ icon, trailingIcon, iconClassName, children }: ContentProps) {
  return (
    <>
      {icon && <Icon name={icon} className={cn("text-[18px]", iconClassName)} />}
      <span className="font-label text-label-lg">{children}</span>
      {trailingIcon && <Icon name={trailingIcon} className={cn("text-[18px]", iconClassName)} />}
    </>
  );
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> &
  ContentProps & { variant?: Variant; gap?: "xs" | "sm" };

export function Button({
  variant = "secondary",
  gap = "xs",
  icon,
  trailingIcon,
  iconClassName,
  className,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(base, gap === "xs" ? "gap-xs" : "gap-sm", variants[variant], className)}
      {...rest}
    >
      <Content icon={icon} trailingIcon={trailingIcon} iconClassName={iconClassName}>
        {children}
      </Content>
    </button>
  );
}

type LinkButtonProps = ContentProps & {
  href: string;
  variant?: Variant;
  gap?: "xs" | "sm";
  className?: string;
};

export function LinkButton({
  href,
  variant = "primary",
  gap = "xs",
  icon,
  trailingIcon,
  iconClassName,
  className,
  children,
}: LinkButtonProps) {
  return (
    <Link href={href} className={cn(base, gap === "xs" ? "gap-xs" : "gap-sm", variants[variant], className)}>
      <Content icon={icon} trailingIcon={trailingIcon} iconClassName={iconClassName}>
        {children}
      </Content>
    </Link>
  );
}
