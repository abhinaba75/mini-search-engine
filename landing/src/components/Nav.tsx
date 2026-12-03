import { ArrowUpRight, Download, Menu } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { GithubMark } from "@/components/GithubMark";
import { REPO, VERSION } from "@/lib/site";

const LINKS = [
  { href: "#demo", label: "The search" },
  { href: "#why", label: "Why it works" },
  { href: "#formats", label: "Formats" },
  { href: "#engine", label: "The engine" },
  { href: "#faq", label: "FAQ" },
];

export function Nav() {
  return (
    <header className="sticky top-0 z-40 bg-paper">
      <div className="bg-ink text-paper">
        <div className="mx-auto flex h-8 max-w-[1440px] items-center justify-center gap-2 overflow-hidden px-4">
          <span className="size-1 shrink-0 bg-brand" aria-hidden="true" />
          <p className="truncate font-mono text-[8.5px] uppercase tracking-[0.2em] text-paper/80">
            <span className="sm:hidden">Local-first · no account · zero requests</span>
            <span className="hidden sm:inline">
              The local archive — no account, no telemetry, zero requests
            </span>
          </p>
        </div>
      </div>

      <div className="border-b border-line">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-8 px-5 sm:h-[70px] sm:px-10">
          <a
            href="#top"
            aria-label="MiniSearch home"
            className="shrink-0 text-[23px] font-extrabold italic leading-none tracking-[-0.075em] text-brand sm:text-[26px]"
          >
            MINISEARCH
          </a>

          <nav aria-label="Main" className="hidden items-center gap-7 lg:flex">
            {LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-[10px] font-medium uppercase tracking-[0.16em] text-ink/75 transition-colors hover:text-brand"
              >
                {link.label}
              </a>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-2 sm:gap-4">
            <a
              href={REPO}
              target="_blank"
              rel="noreferrer"
              className="hidden items-center gap-1.5 text-[10px] font-medium uppercase tracking-[0.14em] text-ink/70 transition-colors hover:text-brand sm:flex"
            >
              <GithubMark className="size-3.5" />
              GitHub
              <ArrowUpRight className="size-3 text-ink/40" aria-hidden="true" />
            </a>

            <Button
              asChild
              className="h-9 px-4 text-[10px] font-medium uppercase tracking-[0.14em] sm:px-5"
            >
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
                  className="size-9 lg:hidden"
                  aria-label="Open navigation"
                >
                  <Menu className="size-5" aria-hidden="true" />
                </Button>
              </SheetTrigger>
              <SheetContent side="right" className="w-[88vw] max-w-[360px] border-l border-ink bg-paper">
                <SheetHeader className="border-b border-line pb-4">
                  <SheetTitle className="text-left text-[22px] font-extrabold italic leading-none tracking-[-0.07em] text-brand">
                    MINISEARCH
                  </SheetTitle>
                  <SheetDescription className="text-left font-mono text-[9px] uppercase tracking-[0.16em] text-muted-foreground">
                    {VERSION} · local-first
                  </SheetDescription>
                </SheetHeader>

                <nav aria-label="Mobile" className="flex flex-col px-4">
                  {[...LINKS, { href: "#download", label: "Download" }].map((link) => (
                    <a
                      key={link.href}
                      href={link.href}
                      className="flex items-center justify-between border-b border-line py-4 text-[12px] font-medium uppercase tracking-[0.14em]"
                    >
                      {link.label}
                      <ArrowUpRight className="size-4 text-muted-foreground" aria-hidden="true" />
                    </a>
                  ))}
                </nav>

                <div className="mt-auto flex flex-col gap-2 p-4">
                  <Button asChild className="h-11 text-[10px] uppercase tracking-[0.14em]">
                    <a href="#download">
                      <Download className="size-4" aria-hidden="true" />
                      Get the app
                    </a>
                  </Button>
                  <Button
                    asChild
                    variant="outline"
                    className="h-11 border-ink text-[10px] uppercase tracking-[0.14em]"
                  >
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
      </div>
    </header>
  );
}
