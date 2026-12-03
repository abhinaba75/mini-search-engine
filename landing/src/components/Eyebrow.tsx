import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type EyebrowProps = {
  children: ReactNode;
  tone?: "light" | "dark";
  className?: string;
};

export function Eyebrow({ children, tone = "light", className }: EyebrowProps) {
  return (
    <p
      className={cn(
        "flex items-center gap-2 font-mono text-[8.5px] font-medium uppercase tracking-[0.22em]",
        tone === "dark" ? "text-paper/55" : "text-muted-foreground",
        className,
      )}
    >
      <span
        aria-hidden="true"
        className={cn("size-1.5", tone === "dark" ? "bg-brand" : "bg-brand")}
      />
      {children}
    </p>
  );
}
