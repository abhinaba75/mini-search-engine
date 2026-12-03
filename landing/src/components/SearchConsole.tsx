import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, Lock, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { buildSnippet, INDEX, search, type Hit, type ParsedQuery } from "@/lib/search";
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
      <summary className="inline-flex cursor-pointer list-none items-center gap-1 font-mono text-[8.5px] uppercase tracking-[0.14em] text-ink/60 transition-colors hover:text-brand [&::-webkit-details-marker]:hidden">
        Why this ranked
        <ChevronDown
          className="size-3 transition-transform duration-200 group-open/why:rotate-180"
          aria-hidden="true"
        />
      </summary>

      <div className="mt-2 border border-line bg-paper-deep/60">
        <div className="grid grid-cols-[1.4fr_repeat(4,1fr)] gap-1 border-b border-line px-2.5 py-1.5 font-mono text-[8.5px] uppercase tracking-wider text-muted-foreground">
          <span>Term</span>
          <span className="text-right">TF</span>
          <span className="text-right">DF</span>
          <span className="text-right">IDF</span>
          <span className="text-right">BM25</span>
        </div>
        {hit.terms.map((term) => (
          <div
            key={term.term}
            className="grid grid-cols-[1.4fr_repeat(4,1fr)] gap-1 px-2.5 py-1 font-mono text-[10px] tabular-nums"
          >
            <span className="truncate text-ink/80">{term.term}</span>
            <span className="text-right text-muted-foreground">{term.tf}</span>
            <span className="text-right text-muted-foreground">{term.df}</span>
            <span className="text-right text-muted-foreground">{term.idf.toFixed(2)}</span>
            <span className="text-right font-medium text-brand">{term.bm25.toFixed(2)}</span>
          </div>
        ))}
        <p className="border-t border-line px-2.5 py-1.5 font-mono text-[8.5px] leading-relaxed text-muted-foreground">
          title +{hit.titleBoost.toFixed(2)} · phrase +{hit.phraseBoost.toFixed(2)} · total{" "}
          {hit.score.toFixed(2)} · {hit.note.wordCount} tokens
        </p>
      </div>
    </details>
  );
}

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
    <p className="mt-2 line-clamp-2 text-[11.5px] leading-[1.65] text-ink/65">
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
    <div className="border border-ink bg-paper">
      <div className="flex items-center justify-between gap-3 border-b border-ink px-4 py-2.5 sm:px-5">
        <div className="flex items-center gap-3">
          <span className="text-[15px] font-extrabold italic leading-none tracking-[-0.06em] text-brand">
            MINISEARCH
          </span>
          <span className="border border-ink px-1.5 py-0.5 font-mono text-[7.5px] uppercase tracking-[0.18em] text-ink">
            Sample
          </span>
        </div>
        <span className="font-mono text-[8.5px] uppercase tracking-[0.16em] text-muted-foreground">
          {INDEX.length} notes
        </span>
      </div>

      <div className="border-b border-line p-4 sm:p-5">
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink"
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
            className="h-12 border-ink bg-paper pl-9 pr-14 font-mono text-[12.5px] placeholder:font-sans placeholder:text-[12px] placeholder:text-muted-foreground focus-visible:border-brand focus-visible:ring-0 [&::-webkit-search-cancel-button]:hidden"
          />
          <kbd className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 border border-line bg-paper px-1.5 py-0.5 font-mono text-[9px] text-muted-foreground">
            /
          </kbd>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <span className="mr-1 font-mono text-[8px] uppercase tracking-[0.16em] text-muted-foreground">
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
                "h-6 border-line bg-transparent px-2 font-mono text-[9px] font-normal normal-case tracking-normal text-muted-foreground hover:border-ink hover:bg-transparent hover:text-ink",
                query === suggestion.value && "border-ink bg-ink text-paper hover:text-paper",
              )}
            >
              {suggestion.label}
            </Button>
          ))}
        </div>
      </div>

      <div className="flex items-center gap-2 border-b border-line px-4 py-2 font-mono text-[8.5px] uppercase tracking-[0.12em] text-muted-foreground sm:px-5">
        <span aria-live="polite" className="font-medium text-ink">
          {outcome.hits.length} {plural(outcome.hits.length)}
        </span>
        <span aria-hidden="true">/</span>
        <span>{outcome.ms.toFixed(1)} ms</span>
        <span aria-hidden="true">/</span>
        <span className="truncate">BM25 in this tab</span>
      </div>

      <div className="console-scroll max-h-[500px] overflow-y-auto">
        {hits.length > 0 ? (
          hits.map((hit, index) => (
            <article
              key={hit.note.id}
              className={cn(
                "grid grid-cols-[auto_minmax(0,1fr)] gap-3 border-b border-line px-4 py-4 last:border-b-0 sm:px-5",
                index === 0 && "bg-paper-deep/50",
              )}
            >
              <span
                className={cn(
                  "mt-0.5 font-mono text-[9px] tabular-nums",
                  index === 0 ? "text-brand" : "text-muted-foreground",
                )}
              >
                {String(index + 1).padStart(2, "0")}
              </span>

              <div className="min-w-0">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="truncate text-[12px] font-medium uppercase tracking-[0.04em]">
                      {hit.note.title}
                    </h3>
                    <p className="truncate font-mono text-[9px] text-muted-foreground">
                      {hit.note.path}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="font-mono text-[10px] font-medium tabular-nums text-brand">
                      {hit.percent.toFixed(1)}%
                    </p>
                    <p className="font-mono text-[8.5px] tabular-nums text-muted-foreground">
                      BM25 {hit.score.toFixed(2)}
                    </p>
                  </div>
                </div>

                <div className="mt-2 h-0.5 w-full bg-ink/10">
                  <div
                    className="h-full bg-ink"
                    style={{ width: `${Math.max(4, hit.percent)}%` }}
                  />
                </div>

                <Snippet hit={hit} parsed={outcome.parsed} terms={outcome.terms} />
                <Evidence hit={hit} />
              </div>
            </article>
          ))
        ) : (
          <div className="px-5 py-12 text-center">
            <p className="font-display text-xl">
              {query.trim().length === 0 ? "Type a word to search." : "No notes matched."}
            </p>
            <p className="mx-auto mt-2 max-w-[32ch] text-[11px] leading-relaxed text-muted-foreground">
              {query.trim().length === 0
                ? "The sample index holds eight notes about how MiniSearch works."
                : "Try fewer words or drop an exclusion. Stray punctuation is harmless."}
            </p>
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-ink px-4 py-2.5 font-mono text-[8px] uppercase tracking-[0.14em] text-muted-foreground sm:px-5">
        <span className="inline-flex items-center gap-1.5">
          <Lock className="size-3" aria-hidden="true" />
          Nothing leaves this page
        </span>
        <a href="#download" className="transition-colors hover:text-brand">
          Index your own folder →
        </a>
      </div>
    </div>
  );
}
