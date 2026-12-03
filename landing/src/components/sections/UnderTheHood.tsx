import { useState } from "react";
import { Terminal } from "lucide-react";
import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { CopyButton } from "@/components/CopyButton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PIPELINE, REPO } from "@/lib/site";

type SnippetKey = "cli" | "api" | "source";

const SNIPPETS: Record<SnippetKey, string> = {
  cli: `python scripts/generate_demo_corpus.py
mini-search serve demo_notes --watch

# same index, from the terminal
mini-search search '"inverted index" -draft'`,
  api: `curl -s localhost:8000/api/health
curl -s "localhost:8000/api/search?q=ranking&limit=20"
curl -s localhost:8000/api/stats

# open http://127.0.0.1:8000/docs for the schema`,
  source: `python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python scripts/generate_demo_corpus.py
mini-search serve demo_notes --watch`,
};

const FILES: Record<SnippetKey, string> = {
  cli: "mini-search · zsh",
  api: "api · curl",
  source: "setup · bash",
};

export function UnderTheHood() {
  const [tab, setTab] = useState<SnippetKey>("cli");

  return (
    <section id="engine" className="relative border-t border-line/80 py-20 sm:py-28">
      <div className="mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid gap-12 lg:grid-cols-[0.92fr_1.08fr] lg:gap-16">
          <div>
            <Reveal>
              <Eyebrow>Under the hood</Eyebrow>
              <h2 className="mt-4 font-display text-[clamp(2.45rem,4.6vw,3.85rem)] leading-[0.97] tracking-[-0.022em]">
                A small engine.
                <br />
                <em className="italic text-brand">Deliberately.</em>
              </h2>
              <p className="mt-5 max-w-[45ch] text-[15px] leading-[1.7] text-muted-foreground">
                SQLite FTS5 retrieves candidates. A separate postings table keeps the BM25
                statistics visible. Python does the scoring, the escaping and the snippets. There
                is no vector store, no daemon and no model to download.
              </p>
            </Reveal>

            <div className="mt-9">
              {PIPELINE.map((item, index) => (
                <Reveal key={item.step} delay={index * 40}>
                  <div className="relative flex gap-4 pb-5 last:pb-0">
                    {index < PIPELINE.length - 1 && (
                      <span
                        aria-hidden="true"
                        className="absolute left-[15px] top-8 h-[calc(100%-1.5rem)] w-px bg-line"
                      />
                    )}
                    <span className="relative z-10 grid size-8 shrink-0 place-items-center rounded-none border border-line bg-card font-mono text-[10px] text-brand">
                      {item.step}
                    </span>
                    <div className="pt-0.5">
                      <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">
                        {item.title}
                      </h3>
                      <p className="mt-0.5 max-w-[42ch] text-[12.5px] leading-relaxed text-muted-foreground">
                        {item.detail}
                      </p>
                    </div>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>

          <Reveal delay={80}>
            <div className="overflow-hidden rounded-2xl border border-line bg-card shadow-none">
              <div className="flex items-center justify-between gap-3 border-b border-line/80 px-4 py-3">
                <span className="inline-flex items-center gap-2 font-mono text-[9.5px] uppercase tracking-[0.16em] text-muted-foreground">
                  <Terminal className="size-3.5 text-brand" aria-hidden="true" />
                  Run it your way
                </span>
                <CopyButton text={SNIPPETS[tab]} />
              </div>

              <Tabs value={tab} onValueChange={(value) => setTab(value as SnippetKey)} className="p-4">
                <TabsList
                  variant="line"
                  className="h-10 w-full justify-start gap-6 rounded-none border-b border-line bg-transparent p-0"
                >
                  {([
                    ["cli", "CLI"],
                    ["api", "REST API"],
                    ["source", "From source"],
                  ] as const).map(([value, label]) => (
                    <TabsTrigger
                      key={value}
                      value={value}
                      className="flex-none rounded-none border-0 border-b-2 border-transparent bg-transparent px-0 pb-2 text-[9px] font-medium uppercase tracking-[0.16em] text-muted-foreground shadow-none data-[state=active]:border-ink data-[state=active]:bg-transparent data-[state=active]:text-ink data-[state=active]:shadow-none"
                    >
                      {label}
                    </TabsTrigger>
                  ))}
                </TabsList>

                {(Object.keys(SNIPPETS) as SnippetKey[]).map((key) => (
                  <TabsContent key={key} value={key} className="mt-3">
                    <div className="overflow-hidden rounded-xl border border-white/10 bg-[#14140f]">
                      <div className="flex items-center gap-2 border-b border-white/10 px-3 py-2">
                        <span className="flex gap-1" aria-hidden="true">
                          <span className="size-1.5 rounded-none bg-[#5a574c]" />
                          <span className="size-1.5 rounded-none bg-[#5a574c]" />
                          <span className="size-1.5 rounded-none bg-[#5a574c]" />
                        </span>
                        <span className="font-mono text-[9.5px] text-[#8f8a7b]">{FILES[key]}</span>
                      </div>
                      <pre className="overflow-x-auto px-4 py-4 font-mono text-[11px] leading-[1.85] text-[#dcd6c6]">
                        <code>
                          {SNIPPETS[key].split("\n").map((line, index) => (
                            <span key={index} className="block">
                              {line.startsWith("#") ? (
                                <span className="text-[#7a7568]">{line}</span>
                              ) : line.startsWith("python") || line.startsWith("pip") || line.startsWith("mini-search") || line.startsWith("curl") ? (
                                <span>
                                  <span className="mr-2 select-none text-[#ff7a85]">$</span>
                                  {line}
                                </span>
                              ) : (
                                line || "\u00a0"
                              )}
                            </span>
                          ))}
                        </code>
                      </pre>
                    </div>
                  </TabsContent>
                ))}
              </Tabs>

              <div className="border-t border-line/80 px-4 py-3.5">
                <p className="font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
                  REST surface · 7 endpoints
                </p>
                <div className="mt-2 flex flex-wrap gap-1">
                  {[
                    "/api/health",
                    "/api/index",
                    "/api/stats",
                    "/api/search",
                    "/api/documents/{id}",
                    "/api/watcher",
                    "/",
                  ].map((endpoint) => (
                    <code
                      key={endpoint}
                      className="rounded border border-line/70 bg-paper/60 px-1.5 py-0.5 font-mono text-[9px] text-ink/65"
                    >
                      {endpoint}
                    </code>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-px border-t border-line/80 bg-line">
                {[
                  { label: "Retrieval", value: "SQLite FTS5" },
                  { label: "Ranking", value: "Lucene BM25" },
                  { label: "Runtime", value: "Python, local" },
                  { label: "Index", value: "One .db file" },
                ].map((spec) => (
                  <div key={spec.label} className="bg-card px-4 py-3">
                    <p className="font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
                      {spec.label}
                    </p>
                    <p className="mt-0.5 text-[12px] font-medium">{spec.value}</p>
                  </div>
                ))}
              </div>
            </div>

            <p className="mt-3 text-center font-mono text-[9.5px] uppercase tracking-[0.14em] text-muted-foreground">
              No daemon · no Docker · no external database
            </p>
            <p className="mt-1 text-center text-[11.5px] text-muted-foreground">
              <a href={REPO} target="_blank" rel="noreferrer" className="underline decoration-line underline-offset-4 hover:text-brand">
                Read the architecture in the repository
              </a>
            </p>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
