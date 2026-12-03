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
    <section className="grain relative overflow-hidden bg-[#14140f] text-[#f4f0e5]">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-40 -top-40 size-[34rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(13,91,75,0.55),transparent_68%)] blur-2xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-52 -left-40 size-[34rem] rounded-full bg-[radial-gradient(circle_at_center,rgba(232,193,90,0.16),transparent_70%)] blur-2xl"
      />

      <div className="relative mx-auto max-w-[1240px] px-5 py-20 sm:px-8 sm:py-28">
        <div className="grid gap-12 lg:grid-cols-[0.92fr_1.08fr] lg:items-center lg:gap-16">
          <div>
            <Reveal>
              <Eyebrow tone="dark">Why this ranked</Eyebrow>
              <h2 className="mt-4 font-serif text-[clamp(2.45rem,4.6vw,3.85rem)] leading-[0.97] tracking-[-0.022em]">
                A result you can
                <br />
                <em className="italic text-sun">argue with.</em>
              </h2>
              <p className="mt-5 max-w-[44ch] text-[15px] leading-[1.75] text-[#b3ad9d]">
                Most search boxes ask for trust. This one hands you the arithmetic: which terms
                matched, how rare each one is, and what it contributed. The top hit should make
                sense before you open it.
              </p>
            </Reveal>

            <Reveal delay={100}>
              <ul className="mt-8 space-y-5">
                {POINTS.map((point, index) => (
                  <li key={point.title} className="flex gap-4">
                    <span className="mt-0.5 font-mono text-[10px] text-sun/80">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <div>
                      <h3 className="text-[14px] font-medium text-[#f0ebdf]">{point.title}</h3>
                      <p className="mt-1 max-w-[46ch] text-[13px] leading-[1.65] text-[#a39d8d]">
                        {point.body}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </Reveal>
          </div>

          <Reveal delay={80}>
            <div className="rounded-2xl border border-white/12 bg-white/[0.035] p-5 shadow-[0_40px_80px_-40px_rgba(0,0,0,0.8)] backdrop-blur-sm sm:p-6">
              <div className="flex items-center justify-between gap-3 border-b border-white/10 pb-4">
                <span className="font-mono text-[9px] uppercase tracking-[0.18em] text-[#a8a292]">
                  Why this ranked #1
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-sun/25 bg-sun/10 px-2 py-0.5 font-mono text-[8.5px] uppercase tracking-[0.14em] text-sun">
                  <span className="size-1 rounded-full bg-sun blink" aria-hidden="true" />
                  sample evidence
                </span>
              </div>

              <div className="mt-4 flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-serif text-[1.55rem] leading-tight">
                    How BM25 actually ranks
                  </h3>
                  <p className="mt-1 font-mono text-[10px] text-[#8f8a7b]">search/ranking.md</p>
                </div>
                <div className="text-right">
                  <p className="font-serif text-[2.1rem] leading-none text-sun">8.42</p>
                  <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.1em] text-[#8f8a7b]">
                    100% normalized
                  </p>
                </div>
              </div>

              <div className="mt-5 overflow-hidden rounded-xl border border-white/10 bg-black/20">
                <div className="grid grid-cols-[1.5fr_repeat(4,1fr)] gap-1 border-b border-white/10 px-3 py-2 font-mono text-[8.5px] uppercase tracking-[0.12em] text-[#8a8577]">
                  <span>Term</span>
                  <span className="text-right">TF</span>
                  <span className="text-right">DF</span>
                  <span className="text-right">IDF</span>
                  <span className="text-right">BM25</span>
                </div>
                {TERMS.map((term) => (
                  <div
                    key={term.term}
                    className="grid grid-cols-[1.5fr_repeat(4,1fr)] gap-1 border-b border-white/[0.06] px-3 py-2 font-mono text-[11px] tabular-nums last:border-0"
                  >
                    <span className="text-[#ded8c8]">{term.term}</span>
                    <span className="text-right text-[#8f8a7b]">{term.tf}</span>
                    <span className="text-right text-[#8f8a7b]">{term.df}</span>
                    <span className="text-right text-[#8f8a7b]">{term.idf}</span>
                    <span className="text-right font-medium text-[#8fd4b8]">{term.bm25}</span>
                  </div>
                ))}
              </div>

              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 font-mono text-[9px] text-[#8f8a7b]">
                <span>doc length 184 tokens</span>
                <span>phrase boost +0.50</span>
                <span>title boost +0.32</span>
              </div>

              <p className="mt-4 overflow-x-auto rounded-lg border border-white/10 bg-black/25 px-3 py-2.5 font-mono text-[10.5px] leading-relaxed text-[#c9c3b2]">
                score = IDF · tf(k₁+1) / (tf + k₁(1−b+b·dl/avgdl))
                <span className="ml-2 text-[#7e796b]">k₁ = 1.2 · b = 0.75</span>
              </p>
            </div>
          </Reveal>
        </div>

        <Reveal delay={60} className="mt-16">
          <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5 sm:p-7">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-[#8f8a7b]">
                  Measured, not estimated
                </p>
                <h3 className="mt-1.5 font-serif text-2xl">Two folders, same laptop.</h3>
              </div>
              <p className="max-w-[42ch] text-[11.5px] leading-relaxed text-[#8f8a7b]">
                Python 3.12, SQLite 3.45, mixed queries that include deliberately broad ones.
                Conservative numbers, published with the source.
              </p>
            </div>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              {BENCH.map((row) => (
                <div
                  key={row.files}
                  className="grid grid-cols-[auto_1fr] items-center gap-x-5 gap-y-1 rounded-xl border border-white/10 bg-black/20 px-4 py-4"
                >
                  <p className="font-serif text-[2.2rem] leading-none text-[#f0ebdf]">
                    {row.files}
                    <span className="ml-1 font-mono text-[9px] uppercase tracking-wider text-[#8f8a7b]">
                      notes
                    </span>
                  </p>
                  <dl className="col-span-2 grid grid-cols-2 gap-x-4 gap-y-1 font-mono text-[10px] text-[#a39d8d] sm:col-span-1">
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#7e796b]">index</dt>
                      <dd>{row.index}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#7e796b]">rate</dt>
                      <dd>{row.files_s}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#7e796b]">P50</dt>
                      <dd className="text-[#8fd4b8]">{row.p50}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[#7e796b]">P95</dt>
                      <dd>{row.p95}</dd>
                    </div>
                    <div className="col-span-2 flex justify-between gap-2 border-t border-white/[0.07] pt-1">
                      <dt className="text-[#7e796b]">database</dt>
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
