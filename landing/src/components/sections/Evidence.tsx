import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";

const TERMS = [
  { term: "ranking", tf: 4, df: 12, idf: "2.41", bm25: "6.42" },
  { term: "note", tf: 3, df: 18, idf: "1.92", bm25: "3.11" },
  { term: "search", tf: 2, df: 9, idf: "2.18", bm25: "2.04" },
];

const POINTS = [
  {
    title: "Positive IDF, by design.",
    body: "Raw FTS5 floors IDF at 1e-6, so a term present in every note prints as negative zero. The Lucene formulation stays positive and well separated.",
  },
  {
    title: "Two boosts, both visible.",
    body: "Exact phrases and filename matches are added after the term score, with their own line in the evidence panel. No hidden fudge factor.",
  },
  {
    title: "Normalized, not invented.",
    body: "Relevance is 100 × score ÷ top score. The bar is a proportion of the best hit, and the raw BM25 number sits next to it.",
  },
];

const BENCH = [
  { files: "500", index: "3.07 s", files_s: "163 / s", p50: "82 ms", p95: "92 ms", db: "9.55 MB" },
  { files: "2,000", index: "12.52 s", files_s: "160 / s", p50: "137 ms", p95: "146 ms", db: "39.16 MB" },
];

export function Evidence() {
  return (
    <section className="relative overflow-hidden bg-ink text-paper">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-40 -top-40 size-[34rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(229,0,16,0.22),transparent_68%)] blur-2xl"
      />

      <div className="relative mx-auto max-w-[1440px] px-5 py-20 sm:px-10 sm:py-28">
        <div className="grid gap-12 lg:grid-cols-[0.92fr_1.08fr] lg:items-center lg:gap-16">
          <div>
            <Reveal>
              <Eyebrow tone="dark">Why this ranked</Eyebrow>
              <h2 className="font-display mt-4 text-[clamp(2.3rem,4.6vw,3.8rem)] leading-[0.94]">
                A result you can
                <br />
                <em className="text-brand">argue with.</em>
              </h2>
              <p className="mt-5 max-w-[44ch] text-[13.5px] leading-[1.75] text-paper/55 sm:text-[14.5px]">
                Most search boxes ask for trust. This one hands you the arithmetic: which terms
                matched, how rare each one is, and what it contributed. The top hit should make
                sense before you open it.
              </p>
            </Reveal>

            <Reveal delay={100}>
              <ul className="mt-8 border-t border-paper/15">
                {POINTS.map((point, index) => (
                  <li key={point.title} className="flex gap-4 border-b border-paper/15 py-4">
                    <span className="mt-0.5 font-mono text-[9px] text-brand">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <div>
                      <h3 className="text-[10px] font-medium uppercase tracking-[0.14em]">
                        {point.title}
                      </h3>
                      <p className="mt-1.5 max-w-[46ch] text-[12px] leading-[1.7] text-paper/50">
                        {point.body}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </Reveal>
          </div>

          <Reveal delay={80}>
            <div className="border border-paper/20 bg-paper/[0.035] p-5 sm:p-6">
              <div className="flex items-center justify-between gap-3 border-b border-paper/15 pb-4">
                <span className="font-mono text-[8.5px] uppercase tracking-[0.2em] text-paper/50">
                  Why this ranked #1
                </span>
                <span className="inline-flex items-center gap-1.5 border border-brand/60 px-2 py-0.5 font-mono text-[7.5px] uppercase tracking-[0.16em] text-[#ff5a64]">
                  <span className="size-1 bg-brand blink" aria-hidden="true" />
                  Sample evidence
                </span>
              </div>

              <div className="mt-4 flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-display text-[1.45rem] leading-tight">
                    How BM25 actually ranks
                  </h3>
                  <p className="mt-1.5 font-mono text-[9px] text-paper/40">search/ranking.md</p>
                </div>
                <div className="text-right">
                  <p className="font-display text-[2.3rem] leading-none text-[#ff5a64]">8.42</p>
                  <p className="mt-1.5 font-mono text-[8px] uppercase tracking-[0.12em] text-paper/40">
                    100% normalized
                  </p>
                </div>
              </div>

              <div className="mt-5 border border-paper/15">
                <div className="grid grid-cols-[1.5fr_repeat(4,1fr)] gap-1 border-b border-paper/15 px-3 py-2 font-mono text-[8px] uppercase tracking-[0.14em] text-paper/40">
                  <span>Term</span>
                  <span className="text-right">TF</span>
                  <span className="text-right">DF</span>
                  <span className="text-right">IDF</span>
                  <span className="text-right">BM25</span>
                </div>
                {TERMS.map((term) => (
                  <div
                    key={term.term}
                    className="grid grid-cols-[1.5fr_repeat(4,1fr)] gap-1 border-b border-paper/[0.08] px-3 py-2 font-mono text-[10.5px] tabular-nums last:border-0"
                  >
                    <span className="text-paper/85">{term.term}</span>
                    <span className="text-right text-paper/40">{term.tf}</span>
                    <span className="text-right text-paper/40">{term.df}</span>
                    <span className="text-right text-paper/40">{term.idf}</span>
                    <span className="text-right font-medium text-[#ff5a64]">{term.bm25}</span>
                  </div>
                ))}
              </div>

              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 font-mono text-[8px] uppercase tracking-[0.1em] text-paper/40">
                <span>doc length 184 tokens</span>
                <span>phrase boost +0.50</span>
                <span>title boost +0.32</span>
              </div>

              <p className="mt-4 overflow-x-auto border border-paper/15 bg-black/40 px-3 py-2.5 font-mono text-[10px] leading-relaxed text-paper/70">
                score = IDF · tf(k₁+1) / (tf + k₁(1−b+b·dl/avgdl))
                <span className="ml-2 text-paper/35">k₁ = 1.2 · b = 0.75</span>
              </p>
            </div>
          </Reveal>
        </div>

        <Reveal delay={60} className="mt-16">
          <div className="border-t border-paper/20 pt-6">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="font-mono text-[8.5px] uppercase tracking-[0.2em] text-paper/40">
                  Measured, not estimated
                </p>
                <h3 className="font-display mt-2 text-2xl">Two folders, same laptop.</h3>
              </div>
              <p className="max-w-[42ch] text-[11px] leading-relaxed text-paper/40">
                Python 3.12, SQLite 3.45, mixed queries that include deliberately broad ones.
                Conservative numbers, published with the source.
              </p>
            </div>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              {BENCH.map((row) => (
                <div
                  key={row.files}
                  className="grid grid-cols-[auto_1fr] items-center gap-x-5 gap-y-1 border border-paper/15 px-4 py-4"
                >
                  <p className="font-display text-[2.2rem] leading-none">
                    {row.files}
                    <span className="ml-1 font-mono text-[8px] uppercase tracking-wider text-paper/40">
                      notes
                    </span>
                  </p>
                  <dl className="grid grid-cols-2 gap-x-4 gap-y-1 font-mono text-[9.5px] text-paper/60">
                    <div className="flex justify-between gap-2">
                      <dt className="text-paper/35">index</dt>
                      <dd>{row.index}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-paper/35">rate</dt>
                      <dd>{row.files_s}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-paper/35">P50</dt>
                      <dd className="text-[#ff5a64]">{row.p50}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-paper/35">P95</dt>
                      <dd>{row.p95}</dd>
                    </div>
                    <div className="col-span-2 flex justify-between gap-2 border-t border-paper/10 pt-1">
                      <dt className="text-paper/35">database</dt>
                      <dd>{row.db}</dd>
                    </div>
                  </dl>
                </div>
              ))}
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
