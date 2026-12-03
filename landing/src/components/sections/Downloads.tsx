import { Apple, ArrowUpRight, Download, FileArchive, Laptop, Terminal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { CopyButton } from "@/components/CopyButton";
import {
  CHECKSUMS,
  LATEST,
  PLATFORMS,
  REPO,
  SAMPLE_CORPUS,
  VERSION,
  type Platform,
} from "@/lib/site";

const ICONS: Record<string, typeof Apple> = {
  macos: Apple,
  windows: Laptop,
  linux: Terminal,
};

const SOURCE = `git clone ${REPO}.git
cd mini-search-engine
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m desktop.app`;

function PlatformCard({ platform, delay }: { platform: Platform; delay: number }) {
  const Icon = ICONS[platform.id] ?? FileArchive;

  return (
    <Reveal delay={delay}>
      <article className="flex h-full flex-col rounded-2xl border border-line/90 bg-card p-5 transition duration-300 hover:-translate-y-0.5 hover:shadow-[0_24px_50px_-30px_rgba(23,23,15,0.35)]">
        <div className="flex items-center justify-between gap-3">
          <span className="grid size-9 place-items-center rounded-[10px] border border-line/80 bg-paper/70">
            <Icon className="size-4 text-ink/80" aria-hidden="true" />
          </span>
          <span className="font-mono text-[9px] uppercase tracking-[0.12em] text-muted-foreground">
            {platform.arch}
          </span>
        </div>

        <h3 className="mt-4 font-serif text-[1.75rem] leading-none">{platform.name}</h3>
        <p className="mt-1.5 text-[12px] text-muted-foreground">{platform.runtime}</p>

        <code className="mt-4 block break-all rounded-md border border-line/70 bg-paper/60 px-2.5 py-1.5 font-mono text-[9.5px] leading-relaxed text-ink/70">
          {platform.file}
        </code>

        <Button asChild className="mt-3 h-10 w-full rounded-full text-[13px]">
          <a href={platform.href}>
            <Download className="size-3.5" aria-hidden="true" />
            Download
          </a>
        </Button>

        {platform.alt && (
          <a
            href={platform.alt.href}
            className="mt-2.5 inline-flex items-center justify-center gap-1 text-center text-[11.5px] text-muted-foreground underline decoration-line underline-offset-4 transition-colors hover:text-brand"
          >
            {platform.alt.label}
            <ArrowUpRight className="size-3" aria-hidden="true" />
          </a>
        )}

        <p className="mt-auto pt-4 text-[11px] leading-relaxed text-muted-foreground">
          {platform.note}
        </p>
      </article>
    </Reveal>
  );
}

export function Downloads() {
  return (
    <section id="download" className="relative border-t border-line/80 bg-paper-deep/40 py-20 sm:py-28">
      <div className="mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-end">
          <Reveal>
            <Eyebrow>Get MiniSearch</Eyebrow>
            <h2 className="mt-4 font-serif text-[clamp(2.45rem,4.6vw,3.85rem)] leading-[0.97] tracking-[-0.022em]">
              Take it to
              <br />
              <em className="italic text-brand">your folder.</em>
            </h2>
          </Reveal>
          <Reveal delay={80}>
            <p className="max-w-[46ch] text-[15px] leading-[1.7] text-muted-foreground lg:pb-1.5">
              A native window on macOS, Windows and Linux, wrapping the same engine and interface.
              Portable builds, no account, no installer phoning home.
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-2 font-mono text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
              <a
                href={LATEST}
                target="_blank"
                rel="noreferrer"
                className="rounded-full border border-brand/20 bg-brand-soft/60 px-2.5 py-1 text-brand transition-colors hover:bg-brand-soft"
              >
                Release {VERSION}
              </a>
              <span>MIT licensed</span>
              <span aria-hidden="true">·</span>
              <span>Unsigned</span>
            </div>
          </Reveal>
        </div>

        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {PLATFORMS.map((platform, index) => (
            <PlatformCard key={platform.id} platform={platform} delay={index * 60} />
          ))}
        </div>

        <Reveal delay={60}>
          <div className="mt-4 flex flex-col gap-3 rounded-xl border border-sun/40 bg-sun/10 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[12px] leading-relaxed text-ink/80">
              <strong className="font-semibold">These binaries are unsigned.</strong> Verify the
              file against the published checksums before you open it, and expect Gatekeeper to
              ask for a right-click Open on macOS.
            </p>
            <a
              href={CHECKSUMS}
              className="inline-flex shrink-0 items-center gap-1 font-mono text-[10.5px] text-brand underline decoration-brand/30 underline-offset-4 hover:decoration-brand"
            >
              SHA256SUMS.txt
              <ArrowUpRight className="size-3" aria-hidden="true" />
            </a>
          </div>
        </Reveal>

        <div className="mt-4 grid gap-4 lg:grid-cols-[1.02fr_0.98fr]">
          <Reveal delay={80}>
            <div className="flex h-full flex-col rounded-2xl border border-line/90 bg-card p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted-foreground">
                    Or run it from source
                  </p>
                  <h3 className="mt-1.5 font-serif text-2xl leading-none">Two commands, no build step.</h3>
                </div>
                <CopyButton text={SOURCE} />
              </div>
              <pre className="mt-4 overflow-x-auto rounded-xl border border-white/10 bg-[#14140f] px-4 py-3.5 font-mono text-[10.5px] leading-[1.9] text-[#dcd6c6]">
                <code>{SOURCE}</code>
              </pre>
              <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-3">
                <a
                  href={REPO}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[11.5px] text-muted-foreground underline decoration-line underline-offset-4 hover:text-brand"
                >
                  Full setup notes in the README
                  <ArrowUpRight className="size-3" aria-hidden="true" />
                </a>
                <span className="font-mono text-[9px] uppercase tracking-[0.12em] text-muted-foreground">
                  Python 3.10+
                </span>
              </div>
            </div>
          </Reveal>

          <Reveal delay={120}>
            <div className="flex h-full flex-col justify-between gap-4 rounded-2xl border border-line/90 bg-brand p-5 text-paper">
              <div>
                <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-paper/60">
                  Not ready to install?
                </p>
                <h3 className="mt-1.5 font-serif text-[1.6rem] leading-tight">
                  Start with the messy sample corpus.
                </h3>
                <p className="mt-2 max-w-[38ch] text-[12px] leading-relaxed text-paper/70">
                  Twenty-five topical notes, six valid oddities (UTF-16, Latin-1, nested folders,
                  literal script tags) and five files a resilient reader has to skip and explain.
                </p>
              </div>
              <Button
                asChild
                className="h-10 w-fit rounded-full bg-sun text-ink hover:bg-sun/90"
              >
                <a href={SAMPLE_CORPUS.href}>
                  <Download className="size-3.5" aria-hidden="true" />
                  Download sample notes
                </a>
              </Button>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
