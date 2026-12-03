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
      <article className="flex h-full flex-col border border-line bg-paper p-5">
        <div className="flex items-center justify-between gap-3 border-b border-line pb-4">
          <span className="grid size-8 place-items-center bg-paper-deep">
            <Icon className="size-4 text-ink" aria-hidden="true" />
          </span>
          <span className="font-mono text-[8px] uppercase tracking-[0.14em] text-muted-foreground">
            {platform.arch}
          </span>
        </div>

        <h3 className="font-display mt-5 text-[1.9rem] leading-none">{platform.name}</h3>
        <p className="mt-1.5 text-[11px] text-muted-foreground">{platform.runtime}</p>

        <code className="mt-4 block break-all border border-line bg-paper-deep/60 px-2.5 py-1.5 font-mono text-[9px] leading-relaxed text-ink/65">
          {platform.file}
        </code>

        <Button asChild className="mt-3 h-10 w-full text-[9.5px] uppercase tracking-[0.16em]">
          <a href={platform.href}>
            <Download className="size-3.5" aria-hidden="true" />
            Download
          </a>
        </Button>

        {platform.alt && (
          <a
            href={platform.alt.href}
            className="mt-2.5 inline-flex items-center justify-center gap-1 text-center text-[10px] uppercase tracking-[0.1em] text-muted-foreground underline decoration-line underline-offset-4 transition-colors hover:text-brand"
          >
            {platform.alt.label}
            <ArrowUpRight className="size-3" aria-hidden="true" />
          </a>
        )}

        <p className="mt-auto pt-4 text-[10.5px] leading-relaxed text-muted-foreground">
          {platform.note}
        </p>
      </article>
    </Reveal>
  );
}

export function Downloads() {
  return (
    <section id="download" className="border-t border-line bg-paper-deep py-20 sm:py-24">
      <div className="mx-auto max-w-[1440px] px-5 sm:px-10">
        <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-end">
          <Reveal>
            <Eyebrow>Get MiniSearch</Eyebrow>
            <h2 className="font-display mt-4 text-[clamp(2.3rem,4.6vw,3.8rem)] leading-[0.94]">
              Take it to
              <br />
              <em className="text-brand">your folder.</em>
            </h2>
          </Reveal>
          <Reveal delay={80}>
            <p className="max-w-[46ch] text-[13.5px] leading-[1.7] text-muted-foreground lg:pb-1.5">
              A native window on macOS, Windows and Linux, wrapping the same engine and interface.
              Portable builds, no account, no installer phoning home.
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-2 font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
              <a
                href={LATEST}
                target="_blank"
                rel="noreferrer"
                className="border border-ink px-2.5 py-1 text-ink transition-colors hover:bg-ink hover:text-paper"
              >
                Release {VERSION}
              </a>
              <span>MIT licensed</span>
              <span aria-hidden="true">/</span>
              <span className="text-brand">Unsigned</span>
            </div>
          </Reveal>
        </div>

        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {PLATFORMS.map((platform, index) => (
            <PlatformCard key={platform.id} platform={platform} delay={index * 60} />
          ))}
        </div>

        <Reveal delay={60}>
          <div className="mt-4 flex flex-col gap-3 border border-brand bg-brand-soft px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[11.5px] leading-relaxed text-ink/75">
              <strong className="font-semibold uppercase tracking-[0.06em]">These binaries are unsigned.</strong>{" "}
              Verify the file against the published checksums before you open it, and expect
              Gatekeeper to ask for a right-click Open on macOS.
            </p>
            <a
              href={CHECKSUMS}
              className="inline-flex shrink-0 items-center gap-1 font-mono text-[9px] uppercase tracking-[0.14em] text-brand underline decoration-brand/40 underline-offset-4 hover:decoration-brand"
            >
              SHA256SUMS.txt
              <ArrowUpRight className="size-3" aria-hidden="true" />
            </a>
          </div>
        </Reveal>

        <div className="mt-4 grid gap-4 lg:grid-cols-[1.02fr_0.98fr]">
          <Reveal delay={80}>
            <div className="flex h-full flex-col border border-line bg-paper p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-mono text-[8px] uppercase tracking-[0.18em] text-muted-foreground">
                    Or run it from source
                  </p>
                  <h3 className="font-display mt-2 text-2xl leading-none">
                    Two commands, no build step.
                  </h3>
                </div>
                <CopyButton text={SOURCE} />
              </div>
              <pre className="mt-4 overflow-x-auto bg-ink px-4 py-3.5 font-mono text-[10px] leading-[1.9] text-paper/80">
                <code>{SOURCE}</code>
              </pre>
              <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-3">
                <a
                  href={REPO}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[10px] uppercase tracking-[0.1em] text-muted-foreground underline decoration-line underline-offset-4 hover:text-brand"
                >
                  Full setup notes in the README
                  <ArrowUpRight className="size-3" aria-hidden="true" />
                </a>
                <span className="font-mono text-[8px] uppercase tracking-[0.12em] text-muted-foreground">
                  Python 3.10+
                </span>
              </div>
            </div>
          </Reveal>

          <Reveal delay={120}>
            <div className="flex h-full flex-col justify-between gap-5 bg-ink p-5 text-paper">
              <div>
                <p className="font-mono text-[8px] uppercase tracking-[0.18em] text-paper/45">
                  Campaign sample
                </p>
                <h3 className="font-display mt-2 text-[1.7rem] leading-tight">
                  Start with the messy sample corpus.
                </h3>
                <p className="mt-2 max-w-[40ch] text-[11.5px] leading-relaxed text-paper/55">
                  Twenty-five topical notes, six valid oddities (UTF-16, Latin-1, nested folders,
                  literal script tags) and five files a resilient reader has to skip and explain.
                </p>
              </div>
              <Button
                asChild
                className="h-10 w-fit bg-paper px-5 text-[9.5px] uppercase tracking-[0.16em] text-ink hover:bg-brand hover:text-paper"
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
