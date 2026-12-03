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
        "flex items-center gap-2 font-mono text-[10px] font-medium uppercase tracking-[0.2em]",
        tone === "dark" ? "text-[#b5b0a0]" : "text-muted-foreground",
        className,
      )}
    >
      <span
        aria-hidden="true"
        className={cn("size-1.5 rounded-full", tone === "dark" ? "bg-sun" : "bg-brand")}
      />
      {children}
    </p>
  );
}
