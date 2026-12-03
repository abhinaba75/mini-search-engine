import { ArrowRight, ArrowUpRight, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { GithubMark } from "@/components/GithubMark";
import { LATEST, REPO, VERSION } from "@/lib/site";

const COLUMNS = [
  {
    title: "The app",
    links: [
      { label: "The search", href: "#demo" },
      { label: "Why it works", href: "#why" },
      { label: "Formats", href: "#formats" },
      { label: "Download", href: "#download" },
    ],
  },
  {
    title: "The project",
    links: [
      { label: "Source on GitHub", href: REPO, external: true },
      { label: "Release notes", href: LATEST, external: true },
      { label: "README", href: `${REPO}#readme`, external: true },
      { label: "Specification", href: `${REPO}/blob/main/SPEC.md`, external: true },
    ],
  },
  {
    title: "Small print",
    links: [
      { label: "MIT license", href: `${REPO}/blob/main/LICENSE`, external: true },
      { label: "Third-party notices", href: `${REPO}/blob/main/THIRD_PARTY_NOTICES.md`, external: true },
      { label: "Checksums", href: `${REPO}/releases`, external: true },
      { label: "FAQ", href: "#faq" },
    ],
  },
];

export function Footer() {
  return (
    <footer className="bg-ink text-paper">
      <div className="mx-auto max-w-[1440px] px-5 sm:px-10">
        <div className="grid gap-8 border-b border-paper/15 py-14 sm:py-16 lg:grid-cols-[1fr_auto] lg:items-end">
          <Reveal>
            <p className="font-mono text-[8.5px] uppercase tracking-[0.24em] text-paper/40">
              The quiet kind of software
            </p>
            <h2 className="font-display mt-4 max-w-[15ch] text-[clamp(2.4rem,5.2vw,4.2rem)] leading-[0.92]">
              Your notes are already yours.
              <span className="mt-1 block text-brand">Search should be too.</span>
            </h2>
          </Reveal>

          <Reveal delay={80}>
            <div className="flex flex-wrap items-center gap-2.5 lg:justify-end">
              <Button asChild className="h-11 bg-paper px-5 text-[10px] uppercase tracking-[0.16em] text-ink hover:bg-brand hover:text-paper">
                <a href="#download">
                  <Download className="size-4" aria-hidden="true" />
                  Get MiniSearch
                  <ArrowRight className="size-4" aria-hidden="true" />
                </a>
              </Button>
              <Button
                asChild
                variant="outline"
                className="h-11 border-paper/35 bg-transparent px-5 text-[10px] uppercase tracking-[0.16em] text-paper hover:bg-paper hover:text-ink"
              >
                <a href={REPO} target="_blank" rel="noreferrer">
                  <GithubMark className="size-4" />
                  GitHub
                </a>
              </Button>
            </div>
          </Reveal>
        </div>

        <div className="grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-[1.3fr_repeat(3,1fr)]">
          <div>
            <a href="#top" className="inline-block" aria-label="MiniSearch home">
              <span className="text-[26px] font-extrabold italic leading-none tracking-[-0.075em] text-brand">
                MINISEARCH
              </span>
            </a>
            <p className="mt-3 max-w-[27ch] text-[11.5px] leading-relaxed text-paper/50">
              Local, explainable full-text search for the folder you actually have.
            </p>
            <p className="mt-4 inline-flex items-center gap-1.5 border border-paper/20 px-2.5 py-1 font-mono text-[8px] uppercase tracking-[0.14em] text-paper/50">
              <span className="size-1 bg-brand" aria-hidden="true" />
              {VERSION} / MIT
            </p>
          </div>

          {COLUMNS.map((column) => (
            <div key={column.title}>
              <h3 className="font-mono text-[8px] uppercase tracking-[0.2em] text-paper/35">
                {column.title}
              </h3>
              <ul className="mt-3 space-y-2">
                {column.links.map((link) => (
                  <li key={link.label}>
                    <a
                      href={link.href}
                      {...("external" in link && link.external
                        ? { target: "_blank", rel: "noreferrer" }
                        : {})}
                      className="inline-flex items-center gap-1 text-[11.5px] text-paper/60 transition-colors hover:text-paper"
                    >
                      {link.label}
                      {"external" in link && link.external && (
                        <ArrowUpRight className="size-3 text-paper/30" aria-hidden="true" />
                      )}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="border-t border-paper/15 py-8">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="font-mono text-[8px] uppercase tracking-[0.2em] text-paper/35">
                Designed &amp; built by
              </p>
              <p className="mt-2 text-[13px] text-paper/70">
                Abhinaba Das — writer &amp; developer.
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1.5">
                <a
                  href="https://itsabhinaba.in"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[11.5px] text-paper underline decoration-brand underline-offset-4 transition-colors hover:text-brand"
                >
                  itsabhinaba.in
                  <ArrowUpRight className="size-3" aria-hidden="true" />
                </a>
                <a
                  href="https://e075.com"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[11.5px] text-paper underline decoration-brand underline-offset-4 transition-colors hover:text-brand"
                >
                  e075.com
                  <ArrowUpRight className="size-3" aria-hidden="true" />
                </a>
              </div>
            </div>
            <p className="max-w-[34ch] font-mono text-[8px] uppercase leading-relaxed tracking-[0.14em] text-paper/30 sm:text-right">
              More work, writing and builds at itsabhinaba.in and e075.com
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-2 border-t border-paper/15 py-6 font-mono text-[8px] uppercase tracking-[0.14em] text-paper/30 sm:flex-row sm:items-center sm:justify-between">
          <span>© 2026 MiniSearch</span>
          <span>No tracking / no account / no uploads</span>
        </div>
      </div>
    </footer>
  );
}
