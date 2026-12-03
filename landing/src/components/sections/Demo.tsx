import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { SearchConsole } from "@/components/SearchConsole";
import { REPO } from "@/lib/site";

const POINTS = [
  {
    n: "01",
    title: "No server",
    body: "The sample index is scored in this tab. Nothing is posted, uploaded or logged.",
  },
  {
    n: "02",
    title: "Same formula",
    body: "Lucene BM25 with k1 1.2 and b 0.75, the identical math the desktop app runs.",
  },
  {
    n: "03",
    title: "Open the evidence",
    body: "Every hit lists tf, df, IDF and its BM25 contribution. No hidden ordering.",
  },
];

export function Demo() {
  return (
    <section id="demo" className="border-b border-line py-12 sm:py-16">
      <div className="mx-auto grid max-w-[1440px] gap-10 px-5 sm:px-10 lg:grid-cols-[0.78fr_1.22fr] lg:gap-14">
        <Reveal>
          <div className="lg:sticky lg:top-[130px]">
            <Eyebrow>The search edit</Eyebrow>
            <h2 className="font-display mt-4 text-[clamp(2.2rem,4.4vw,3.5rem)] leading-[0.95]">
              Try the index.
              <br />
              Right here.
            </h2>
            <p className="mt-5 max-w-[40ch] text-[13.5px] leading-[1.7] text-muted-foreground">
              Eight notes about how MiniSearch works, ranked in your browser with the same BM25
              idea as the app. Type words, an exact phrase in quotes, or exclude a term with a
              minus.
            </p>

            <div className="mt-8 border-t border-line">
              {POINTS.map((point) => (
                <div key={point.n} className="grid grid-cols-[2.25rem_1fr] gap-3 border-b border-line py-3.5">
                  <span className="font-mono text-[9px] text-brand">{point.n}</span>
                  <div>
                    <h3 className="text-[10px] font-medium uppercase tracking-[0.14em]">
                      {point.title}
                    </h3>
                    <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                      {point.body}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            <a
              href={REPO}
              target="_blank"
              rel="noreferrer"
              className="mt-5 inline-flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-[0.14em] underline decoration-ink/25 underline-offset-4 hover:text-brand hover:decoration-brand"
            >
              Inspect the ranking module
              <span aria-hidden="true">↗</span>
            </a>
          </div>
        </Reveal>

        <Reveal delay={80}>
          <SearchConsole />
        </Reveal>
      </div>
    </section>
  );
}
