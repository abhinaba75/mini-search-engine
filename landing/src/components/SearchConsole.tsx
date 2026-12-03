import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, Lock, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  buildSnippet,
  INDEX,
  search,
  type Hit,
  type ParsedQuery,
} from "@/lib/search";
import { cn } from "@/lib/utils";

const SUGGESTIONS = [
  { label: "ranking", value: "ranking" },
  { label: '"inverted index"', value: '"inverted index"' },
  { label: "folder health", value: "folder health" },
  { label: "ranking -draft", value: "ranking -draft" },
  { label: "xss", value: "xss" },
];

function plural(count: number) {
  return count === 1 ? "result" : "results";
}

function Evidence({ hit }: { hit: Hit }) {
  return (
    <details className="group/why mt-2.5">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1 font-mono text-[10px] uppercase tracking-[0.14em] text-brand transition-colors hover:text-brand-deep [&::-webkit-details-marker]:hidden">
        Why this ranked
        <ChevronDown
          className="size-3 transition-transform duration-200 group-open/why:rotate-180"
          aria-hidden="true"
        />
      </summary>

      <div className="mt-2 overflow-hidden rounded-lg border border-line/80 bg-paper/70">
        <div className="grid grid-cols-[1.4fr_repeat(4,1fr)] gap-1 border-b border-line/70 px-2.5 py-1.5 font-mono text-[9.5px] uppercase tracking-wider text-muted-foreground">
          <span>Term</span>
          <span className="text-right">TF</span>
          <span className="text-right">DF</span>
          <span className="text-right">IDF</span>
          <span className="text-right">BM25</span>
        </div>
        {hit.terms.map((term) => (
          <div
            key={term.term}
            className="grid grid-cols-[1.4fr_repeat(4,1fr)] gap-1 px-2.5 py-1 font-mono text-[10.5px] tabular-nums"
          >
            <span className="truncate text-ink/85">{term.term}</span>
            <span className="text-right text-muted-foreground">{term.tf}</span>
            <span className="text-right text-muted-foreground">{term.df}</span>
            <span className="text-right text-muted-foreground">{term.idf.toFixed(2)}</span>
            <span className="text-right font-medium text-brand">{term.bm25.toFixed(2)}</span>
          </div>
        ))}
        <p className="border-t border-line/70 px-2.5 py-1.5 font-mono text-[9.5px] leading-relaxed text-muted-foreground">
          title +{hit.titleBoost.toFixed(2)} · phrase +{hit.phraseBoost.toFixed(2)} · total{" "}
          {hit.score.toFixed(2)} · {hit.note.wordCount} tokens
        </p>
      </div>
    </details>
  );
}

/** Snippet text becomes React nodes, so note content can never execute as HTML. */
function Snippet({
  hit,
  parsed,
  terms,
}: {
  hit: Hit;
  parsed: ParsedQuery;
  terms: string[];
}) {
  const parts = useMemo(() => buildSnippet(hit.note, parsed, terms), [hit.note, parsed, terms]);

  return (
    <p className="mt-2 line-clamp-2 text-[11.5px] leading-[1.65] text-ink/70">
      {parts.map((part, index) =>
        part.hit ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>,
      )}
    </p>
  );
}

export function SearchConsole() {
  const [query, setQuery] = useState("ranking");
  const inputRef = useRef<HTMLInputElement>(null);
  const outcome = useMemo(() => search(query), [query]);
  const hits = outcome.hits.slice(0, 3);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target?.isContentEditable;
      if (event.key === "/" && !typing) {
        event.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="relative">
      <p className="mb-3 hidden items-center justify-end gap-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground lg:flex">
        Try it — this index is live
        <svg viewBox="0 0 24 24" className="size-3.5 text-brand" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
          <path d="M7 7 17 17" />
          <path d="M17 8v9H8" />
        </svg>
      </p>

      <div className="overflow-hidden rounded-[20px] border border-line bg-card shadow-[0_2px_0_rgba(255,255,255,0.7)_inset,0_40px_80px_-40px_rgba(23,23,15,0.45)]">
        <div className="flex items-center gap-2 border-b border-line/80 bg-paper-deep/70 px-4 py-2.5">
          <span className="flex gap-1.5" aria-hidden="true">
            <span className="size-2 rounded-full bg-clay/70" />
            <span className="size-2 rounded-full bg-sun" />
            <span className="size-2 rounded-full bg-brand/60" />
          </span>
          <span className="ml-1.5 text-[11.5px] font-medium text-ink/80">MiniSearch</span>
          <span className="rounded-full border border-brand/20 bg-brand-soft/70 px-1.5 py-px font-mono text-[8.5px] uppercase tracking-[0.14em] text-brand">
            Local
          </span>
          <span className="ml-auto font-mono text-[9.5px] text-muted-foreground">
            {INDEX.length} notes
          </span>
        </div>

        <div className="border-b border-line/70 p-4 sm:p-5">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              ref={inputRef}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              type="search"
              spellCheck={false}
              autoComplete="off"
              aria-label="Search the eight sample notes"
              placeholder='Words, "exact phrase", or -exclude'
              className="h-11 rounded-xl border-line bg-paper/80 pl-9 pr-14 font-mono text-[13px] shadow-none placeholder:font-sans placeholder:text-[12.5px] focus-visible:border-brand/40 focus-visible:ring-brand/15 [&::-webkit-search-cancel-button]:hidden"
            />
            <kbd className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rounded border border-line bg-card px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
              /
            </kbd>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <span className="mr-1 font-mono text-[9.5px] uppercase tracking-[0.14em] text-muted-foreground/80">
              Try
            </span>
            {SUGGESTIONS.map((suggestion) => (
              <Button
                key={suggestion.value}
                type="button"
                variant="outline"
                size="xs"
                onClick={() => {
                  setQuery(suggestion.value);
                  inputRef.current?.focus();
                }}
                className={cn(
                  "rounded-full border-line/90 bg-transparent px-2 font-mono text-[10px] font-normal text-muted-foreground hover:border-brand/30 hover:bg-brand-soft/50 hover:text-brand",
                  query === suggestion.value && "border-brand/30 bg-brand-soft/60 text-brand",
                )}
              >
                {suggestion.label}
              </Button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 px-4 py-2.5 font-mono text-[10px] text-muted-foreground sm:px-5">
          <span aria-live="polite" className="font-medium text-ink/75">
            {outcome.hits.length} {plural(outcome.hits.length)}
          </span>
          <span aria-hidden="true">·</span>
          <span>{outcome.ms.toFixed(1)} ms</span>
          <span aria-hidden="true">·</span>
          <span className="truncate">BM25 reranked in this tab</span>
        </div>

        <div className="console-scroll max-h-[420px] overflow-y-auto border-t border-line/60">
          {hits.length > 0 ? (
            hits.map((hit, index) => (
              <article
                key={hit.note.id}
                className={cn(
                  "grid grid-cols-[auto_minmax(0,1fr)] gap-3 border-b border-line/60 px-4 py-3.5 last:border-0 sm:px-5",
                  index === 0 && "bg-brand-soft/25",
                )}
              >
                <span
                  className={cn(
                    "mt-0.5 font-mono text-[10px] tabular-nums",
                    index === 0 ? "text-brand" : "text-muted-foreground/60",
                  )}
                >
                  {String(index + 1).padStart(2, "0")}
                </span>
                <div className="min-w-0">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="truncate text-[13.5px] font-semibold leading-snug tracking-[-0.01em]">
                        {hit.note.title}
                      </h3>
                      <p className="truncate font-mono text-[10px] text-muted-foreground">
                        {hit.note.path}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="font-mono text-[11px] font-medium tabular-nums text-brand">
                        {hit.percent.toFixed(1)}%
                      </p>
                      <p className="font-mono text-[9.5px] tabular-nums text-muted-foreground">
                        BM25 {hit.score.toFixed(2)}
                      </p>
                    </div>
                  </div>

                  <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-ink/[0.07]">
                    <div
                      className="h-full rounded-full bg-brand/80"
                      style={{ width: `${Math.max(4, hit.percent)}%` }}
                    />
                  </div>

                  <Snippet hit={hit} parsed={outcome.parsed} terms={outcome.terms} />
                  <Evidence hit={hit} />
                </div>
              </article>
            ))
          ) : (
            <div className="px-5 py-10 text-center">
              <p className="font-serif text-xl text-ink/80">
                {query.trim().length === 0 ? "Type a word to search." : "No notes matched."}
              </p>
              <p className="mx-auto mt-1 max-w-[32ch] text-[11.5px] leading-relaxed text-muted-foreground">
                {query.trim().length === 0
                  ? "The sample index holds eight notes about how MiniSearch works."
                  : "Try fewer words or drop an exclusion. Stray punctuation is harmless."}
              </p>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/70 bg-paper-deep/40 px-4 py-2.5 font-mono text-[9.5px] text-muted-foreground sm:px-5">
          <span className="inline-flex items-center gap-1.5">
            <Lock className="size-3" aria-hidden="true" />
            Nothing leaves this page
          </span>
          <a href="#download" className="inline-flex items-center gap-1 transition-colors hover:text-brand">
            Index your own folder
            <span aria-hidden="true">↗</span>
          </a>
        </div>
      </div>

    </div>
  );
}
