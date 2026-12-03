import { ArrowRight, ArrowUpRight, Download } from "lucide-react";
import { GithubMark } from "@/components/GithubMark";
import { Button } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { LATEST, REPO, VERSION } from "@/lib/site";

const COLUMNS = [
  {
    title: "The app",
    links: [
      { label: "Why MiniSearch", href: "#why" },
      { label: "Supported formats", href: "#formats" },
      { label: "Under the hood", href: "#engine" },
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
    <footer className="grain relative overflow-hidden bg-[#14140f] text-[#f4f0e5]">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-40 -top-40 size-[30rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(13,91,75,0.45),transparent_70%)] blur-2xl"
      />

      <div className="relative mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid gap-8 border-b border-white/10 py-14 sm:py-16 lg:grid-cols-[1fr_auto] lg:items-end">
          <Reveal>
            <p className="font-mono text-[9.5px] uppercase tracking-[0.2em] text-[#8f8a7b]">
              The quiet kind of software
            </p>
            <h2 className="mt-3 max-w-[16ch] font-serif text-[clamp(2.4rem,5vw,4rem)] leading-[0.95] tracking-[-0.02em]">
              Your notes are already yours.
              <em className="mt-1 block italic text-sun">Search should be too.</em>
            </h2>
          </Reveal>

          <Reveal delay={80}>
            <div className="flex flex-wrap items-center gap-2.5 lg:justify-end">
              <Button asChild className="h-11 rounded-full bg-sun px-5 text-ink hover:bg-sun/90">
                <a href="#download">
                  <Download className="size-4" aria-hidden="true" />
                  Get MiniSearch
                  <ArrowRight className="size-4" aria-hidden="true" />
                </a>
              </Button>
              <Button
                asChild
                variant="outline"
                className="h-11 rounded-full border-white/20 bg-transparent px-5 text-[#f4f0e5] hover:bg-white/10 hover:text-[#f4f0e5]"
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
            <a href="#top" className="flex items-center gap-2.5" aria-label="MiniSearch home">
              <span className="grid size-8 place-items-center rounded-[10px] bg-brand text-paper">
                <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" aria-hidden="true">
                  <circle cx="10.5" cy="10.5" r="5.6" />
                  <path d="m15 15 4.2 4.2" />
                </svg>
              </span>
              <span className="text-[17px] font-semibold tracking-[-0.02em]">MiniSearch</span>
            </a>
            <p className="mt-3 max-w-[26ch] text-[12.5px] leading-relaxed text-[#8f8a7b]">
              Local, explainable full-text search for the folder you actually have.
            </p>
            <p className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-white/10 px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.12em] text-[#8f8a7b]">
              <span className="size-1 rounded-full bg-[#8fd4b8]" aria-hidden="true" />
              {VERSION} · MIT
            </p>
          </div>

          {COLUMNS.map((column) => (
            <div key={column.title}>
              <h3 className="font-mono text-[8.5px] uppercase tracking-[0.18em] text-[#7e796b]">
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
                      className="inline-flex items-center gap-1 text-[12.5px] text-[#b3ad9d] transition-colors hover:text-[#f4f0e5]"
                    >
                      {link.label}
                      {"external" in link && link.external && (
                        <ArrowUpRight className="size-3 text-[#7e796b]" aria-hidden="true" />
                      )}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="flex flex-col gap-2 border-t border-white/10 py-6 font-mono text-[9.5px] uppercase tracking-[0.12em] text-[#7e796b] sm:flex-row sm:items-center sm:justify-between">
          <span>© 2026 MiniSearch</span>
          <span>No tracking · no account · no uploads</span>
        </div>
      </div>
    </footer>
  );
}
