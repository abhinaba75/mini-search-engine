import { useEffect, useState } from "react";
import { ArrowUpRight, Download, Menu } from "lucide-react";
import { GithubMark } from "@/components/GithubMark";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { REPO, VERSION } from "@/lib/site";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "#why", label: "Why MiniSearch" },
  { href: "#formats", label: "Formats" },
  { href: "#engine", label: "Under the hood" },
  { href: "#faq", label: "FAQ" },
];

function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <a href="#top" className="group flex items-center gap-2.5" aria-label="MiniSearch home">
      <span className="grid size-8 place-items-center rounded-[10px] bg-brand text-paper shadow-[inset_0_-2px_0_rgba(0,0,0,0.18)]">
        <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" aria-hidden="true">
          <circle cx="10.5" cy="10.5" r="5.6" />
          <path d="m15 15 4.2 4.2" />
        </svg>
      </span>
      <span className="text-[17px] font-semibold tracking-[-0.02em]">MiniSearch</span>
      {!compact && (
        <span className="ml-0.5 rounded-full border border-line bg-card px-2 py-0.5 font-mono text-[10px] tracking-wide text-muted-foreground">
          {VERSION}
        </span>
      )}
    </a>
  );
}

export function Nav() {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={cn(
        "sticky top-0 z-40 transition-all duration-300",
        scrolled
          ? "border-b border-line/80 bg-paper/85 backdrop-blur-md supports-[backdrop-filter]:bg-paper/70"
          : "border-b border-transparent bg-transparent",
      )}
    >
      <div className="mx-auto flex h-16 max-w-[1240px] items-center justify-between gap-6 px-5 sm:px-8">
        <Wordmark />

        <nav aria-label="Main" className="hidden items-center gap-7 lg:flex">
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-[13.5px] text-muted-foreground transition-colors hover:text-foreground"
            >
              {link.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-1.5">
          <a
            href={REPO}
            target="_blank"
            rel="noreferrer"
            className="hidden items-center gap-1.5 rounded-full px-3 py-2 text-[13.5px] text-muted-foreground transition-colors hover:bg-card hover:text-foreground sm:flex"
          >
            <GithubMark className="size-4" />
            GitHub
            <ArrowUpRight className="size-3 text-muted-foreground/60" aria-hidden="true" />
          </a>

          <Button asChild className="h-9 rounded-full px-4 text-[13px]">
            <a href="#download">
              <Download className="size-3.5" aria-hidden="true" />
              Download
            </a>
          </Button>

          <Sheet>
            <SheetTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="ml-0.5 rounded-full lg:hidden"
                aria-label="Open navigation"
              >
                <Menu className="size-5" aria-hidden="true" />
              </Button>
            </SheetTrigger>
            <SheetContent side="right" className="w-[86vw] max-w-[340px] bg-paper">
              <SheetHeader className="pt-2">
                <SheetTitle className="font-serif text-2xl">Where to?</SheetTitle>
                <SheetDescription className="text-[13px] text-muted-foreground">
                  A local-first search engine for the folder you already have.
                </SheetDescription>
              </SheetHeader>

              <nav aria-label="Mobile" className="mt-2 flex flex-col px-4">
                {[...LINKS, { href: "#download", label: "Download" }].map((link) => (
                  <a
                    key={link.href}
                    href={link.href}
                    className="flex items-center justify-between border-b border-line/70 py-3.5 text-[15px]"
                  >
                    {link.label}
                    <ArrowUpRight className="size-4 text-muted-foreground" aria-hidden="true" />
                  </a>
                ))}
              </nav>

              <div className="mt-auto flex flex-col gap-2 p-4">
                <Button asChild className="h-11 rounded-full">
                  <a href="#download">
                    <Download className="size-4" aria-hidden="true" />
                    Get the app
                  </a>
                </Button>
                <Button asChild variant="outline" className="h-11 rounded-full">
                  <a href={REPO} target="_blank" rel="noreferrer">
                    <GithubMark className="size-4" />
                    View the source
                  </a>
                </Button>
              </div>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
