import { ArrowRight, Download, Laptop, ShieldCheck, WifiOff } from "lucide-react";
import { GithubMark } from "@/components/GithubMark";
import { Button } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { SearchConsole } from "@/components/SearchConsole";
import { REPO, STATS } from "@/lib/site";

export function Hero() {
  return (
    <section id="top" className="relative overflow-hidden pb-14 pt-6 sm:pb-20 sm:pt-10">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute -left-52 -top-64 size-[46rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(232,193,90,0.34),transparent_66%)] blur-2xl" />
        <div className="absolute -right-44 -top-20 size-[38rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(13,91,75,0.16),transparent_68%)] blur-2xl" />
        <div className="hairline-grid absolute inset-0 [mask-image:radial-gradient(ellipse_72%_58%_at_50%_0%,#000_35%,transparent_100%)]" />
      </div>

      <div className="mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid items-center gap-12 lg:grid-cols-[minmax(0,0.98fr)_minmax(0,1.06fr)] lg:gap-14">
          <div>
            <Reveal>
              <Eyebrow>Local-first · Explainable · MIT</Eyebrow>
            </Reveal>

            <Reveal delay={60}>
              <h1 className="mt-5 font-serif text-[clamp(3.15rem,6.6vw,5.35rem)] font-normal leading-[0.92] tracking-[-0.028em]">
                Find the note
                <br />
                you{" "}
                <span className="relative whitespace-nowrap">
                  <em className="italic text-brand">forgot</em>
                  <svg
                    viewBox="0 0 200 12"
                    preserveAspectRatio="none"
                    aria-hidden="true"
                    className="absolute -bottom-1 left-0 h-2.5 w-full text-sun"
                  >
                    <path
                      d="M2 8c34-6 78-7 120-4 26 2 48 1 76-2"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="5"
                      strokeLinecap="round"
                    />
                  </svg>
                </span>
                <br />
                you wrote.
              </h1>
            </Reveal>

            <Reveal delay={120}>
              <p className="mt-6 max-w-[47ch] text-[15.5px] leading-[1.7] text-muted-foreground sm:text-base">
                MiniSearch turns one folder of notes, PDFs, Word files and source code into a
                private search engine. Ranked by BM25, explained term by term, and stored in a
                single SQLite file on your disk.
              </p>
            </Reveal>

            <Reveal delay={180}>
              <div className="mt-8 flex flex-wrap items-center gap-2.5">
                <Button
                  asChild
                  size="lg"
                  className="h-12 rounded-full px-6 text-[14.5px] shadow-[0_14px_30px_-14px_rgba(13,91,75,0.85)] transition-transform hover:-translate-y-0.5"
                >
                  <a href="#download">
                    <Download className="size-4" aria-hidden="true" />
                    Download MiniSearch
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </a>
                </Button>
                <Button
                  asChild
                  size="lg"
                  variant="outline"
                  className="h-12 rounded-full border-line bg-card/60 px-5 text-[14.5px] hover:bg-card"
                >
                  <a href={REPO} target="_blank" rel="noreferrer">
                    <GithubMark className="size-4" />
                    Read the source
                  </a>
                </Button>
              </div>
            </Reveal>

            <Reveal delay={240}>
              <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 font-mono text-[10px] uppercase tracking-[0.13em] text-muted-foreground">
                <span className="inline-flex items-center gap-1.5">
                  <Laptop className="size-3.5" aria-hidden="true" />
                  macOS · Windows · Linux
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="size-3.5" aria-hidden="true" />
                  No account
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <WifiOff className="size-3.5" aria-hidden="true" />
                  Works offline
                </span>
              </div>
            </Reveal>
          </div>

          <Reveal delay={140} className="lg:pl-2">
            <SearchConsole />
          </Reveal>
        </div>

        <Reveal delay={200} className="mt-16 sm:mt-20">
          <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line md:grid-cols-4">
            {STATS.map((stat) => (
              <div key={stat.label} className="bg-card/80 px-5 py-5">
                <dt className="sr-only">{stat.label}</dt>
                <dd>
                  <span className="block font-serif text-[2rem] leading-none tracking-[-0.02em]">
                    {stat.value}
                  </span>
                  <span className="mt-2 block max-w-[19ch] text-[11.5px] leading-snug text-muted-foreground">
                    {stat.label}
                  </span>
                </dd>
              </div>
            ))}
          </dl>
        </Reveal>
      </div>
    </section>
  );
}
