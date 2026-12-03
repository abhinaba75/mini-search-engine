import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type CopyButtonProps = {
  text: string;
  className?: string;
  tone?: "light" | "dark";
};

export function CopyButton({ text, className, tone = "light" }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <Button
      type="button"
      variant="ghost"
      size="xs"
      onClick={copy}
      className={cn(
        "gap-1.5 rounded-md font-mono text-[10px]",
        tone === "dark"
          ? "text-[#a8a292] hover:bg-white/10 hover:text-[#f4f0e5]"
          : "text-muted-foreground hover:bg-paper-deep hover:text-ink",
        className,
      )}
      aria-live="polite"
    >
      {copied ? (
        <Check className="size-3 text-brand" aria-hidden="true" />
      ) : (
        <Copy className="size-3" aria-hidden="true" />
      )}
      {copied ? "Copied" : "Copy"}
    </Button>
  );
}
