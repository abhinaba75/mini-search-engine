import { ArrowRight, Play } from "lucide-react";
import { Button } from "@/components/ui/button";

const SERVICE = [
  "macOS · Windows · Linux",
  "No account, ever",
  "Works offline",
  "MIT licensed",
];

export function Hero() {
  return (
    <section id="top" className="bg-paper">
      <div className="group relative h-[74vh] min-h-[540px] w-full overflow-hidden bg-ink sm:max-h-[780px]">
        <img
          src="/images/hero.jpg"
          alt="Hands writing in an open notebook on a sunlit desk"
          className="editorial-image absolute inset-0 size-full object-cover object-[62%_center]"
          fetchPriority="high"
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-r from-black/90 via-black/55 to-black/10"
        />
        <div
          aria-hidden="true"
          className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-black/70 to-transparent"
        />

        <div className="relative mx-auto flex h-full max-w-[1440px] flex-col justify-end px-5 pb-10 sm:px-10 sm:pb-14">
          <div className="max-w-[56rem]">
            <p className="flex items-center gap-2 font-mono text-[9px] uppercase tracking-[0.26em] text-paper/65">
              <span className="size-1.5 bg-brand" aria-hidden="true" />
              The local archive — 001
            </p>
            <h1 className="font-display mt-4 max-w-[17ch] text-[clamp(2.55rem,6.1vw,5.6rem)] leading-[0.9] text-paper">
              Find the note you forgot you wrote.
            </h1>
            <p className="mt-5 max-w-[44ch] text-[13.5px] leading-[1.7] text-paper/75 sm:text-[15px]">
              A local-first search engine for your notes, PDFs, Word files and source code.
              Ranked by BM25, explained term by term, stored in one SQLite file on your disk.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-2.5">
              <Button
                asChild
                className="h-11 bg-paper px-6 text-[10px] font-medium uppercase tracking-[0.16em] text-ink hover:bg-paper/85"
              >
                <a href="#download">
                  Download the app
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </a>
              </Button>
              <Button
                asChild
                variant="outline"
                className="h-11 border-paper/45 bg-transparent px-6 text-[10px] font-medium uppercase tracking-[0.16em] text-paper hover:bg-paper hover:text-ink"
              >
                <a href="#demo">
                  <Play className="size-3" aria-hidden="true" />
                  Try the search
                </a>
              </Button>
            </div>
          </div>
        </div>
      </div>

      <div className="border-b border-line">
        <div className="mx-auto grid max-w-[1440px] grid-cols-2 divide-line px-5 sm:px-10 md:grid-cols-4">
          {SERVICE.map((item, index) => (
            <div
              key={item}
              className={`border-line py-4 font-mono text-[8.5px] uppercase tracking-[0.18em] text-muted-foreground md:border-l md:first:border-l-0 md:pl-5 ${
                index < 2 ? "border-b md:border-b-0" : ""
              } ${index % 2 === 1 ? "border-l pl-4 md:pl-5" : ""}`}
            >
              {item}
            </div>
          ))}
        </div>
      </div>

    </section>
  );
}
