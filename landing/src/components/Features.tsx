import type { ReactNode } from "react";
import { Eye, Files, FolderOpen, LockKeyhole, ShieldCheck } from "lucide-react";
import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { cn } from "@/lib/utils";

type FeatureCardProps = {
  icon: ReactNode;
  kicker: string;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
  delay?: number;
};

function FeatureCard({ icon, kicker, title, children, footer, className, delay }: FeatureCardProps) {
  return (
    <Reveal delay={delay} className={className}>
      <article className="group flex h-full flex-col rounded-2xl border border-line/90 bg-card p-6 transition duration-300 hover:-translate-y-0.5 hover:shadow-none">
        <div className="flex items-start justify-between gap-3">
          <span className="grid size-9 place-items-center rounded-[10px] bg-brand-soft text-brand transition-colors group-hover:bg-brand group-hover:text-paper">
            {icon}
          </span>
          <span className="pt-1 font-mono text-[9px] uppercase tracking-[0.16em] text-muted-foreground/70">
            {kicker}
          </span>
        </div>

        <h3 className="mt-5 font-display text-[1.65rem] leading-[1.1] tracking-[-0.01em]">
          {title}
        </h3>
        <div className="mt-2.5 text-[13.5px] leading-[1.65] text-muted-foreground">{children}</div>

        {footer && (
          <div className="mt-auto pt-5">
            <div className="border-t border-line/70 pt-4">{footer}</div>
          </div>
        )}
      </article>
    </Reveal>
  );
}

const EVIDENCE = [
  { term: "ranking", tf: 4, df: 12, idf: 2.41, bm25: 6.42 },
  { term: "note", tf: 3, df: 18, idf: 1.92, bm25: 3.11 },
  { term: "search", tf: 2, df: 9, idf: 2.18, bm25: 2.04 },
];

const FORMAT_CHIPS = ["md", "txt", "pdf", "docx", "html", "py", "ts", "go", "rs", "sql"];

export function Features() {
  return (
    <section id="why" className="relative border-t border-line/80 py-20 sm:py-28">
      <div className="mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-end">
          <Reveal>
            <Eyebrow>Why it feels different</Eyebrow>
            <h2 className="mt-4 font-display text-[clamp(2.45rem,4.8vw,3.9rem)] leading-[0.97] tracking-[-0.022em]">
              Search that
              <br />
              <em className="italic text-brand">shows its work.</em>
            </h2>
          </Reveal>
          <Reveal delay={80}>
            <p className="max-w-[48ch] text-[15px] leading-[1.7] text-muted-foreground lg:pb-1.5">
              A result is only useful if you can check it. MiniSearch opens the scoring panel,
              names the terms that moved a note to the top, and tells you why a file was left
              out — instead of quietly guessing.
            </p>
          </Reveal>
        </div>

        <div className="mt-12 grid gap-4 md:grid-cols-6">
          <FeatureCard
            className="md:col-span-3"
            delay={40}
            icon={<Eye className="size-4" aria-hidden="true" />}
            kicker="01 / Evidence"
            title="A score you can check."
          >
            Every hit carries term frequency, document frequency, IDF and the exact BM25
            contribution. Open the panel when the order surprises you; ignore it when it doesn't.
            <div className="mt-4 overflow-hidden rounded-xl border border-line/80 bg-paper/60 font-mono text-[10.5px] tabular-nums">
              <div className="grid grid-cols-[1.3fr_repeat(4,1fr)] gap-1 border-b border-line/70 px-3 py-2 text-[9px] uppercase tracking-wider text-muted-foreground">
                <span>Term</span>
                <span className="text-right">TF</span>
                <span className="text-right">DF</span>
                <span className="text-right">IDF</span>
                <span className="text-right">BM25</span>
              </div>
              {EVIDENCE.map((row) => (
                <div
                  key={row.term}
                  className="grid grid-cols-[1.3fr_repeat(4,1fr)] gap-1 px-3 py-1.5"
                >
                  <span className="text-ink/80">{row.term}</span>
                  <span className="text-right text-muted-foreground">{row.tf}</span>
                  <span className="text-right text-muted-foreground">{row.df}</span>
                  <span className="text-right text-muted-foreground">
                    {row.idf.toFixed(2)}
                  </span>
                  <span className="text-right font-medium text-brand">{row.bm25.toFixed(2)}</span>
                </div>
              ))}
            </div>
          </FeatureCard>

          <FeatureCard
            className="md:col-span-3"
            delay={80}
            icon={<Files className="size-4" aria-hidden="true" />}
            kicker="02 / Coverage"
            title="The formats your folder actually holds."
          >
            Markdown and plain text, PDFs, Word documents, HTML and more than twenty source
            languages. One recursive scan, one index, no converters to install. Word tabs and
            line breaks stay word separators, and password-protected PDFs are reported clearly.
            <div className="mt-4 flex flex-wrap gap-1.5">
              {FORMAT_CHIPS.map((extension) => (
                <span
                  key={extension}
                  className="rounded-md border border-line/80 bg-paper/60 px-2 py-1 font-mono text-[10px] text-muted-foreground"
                >
                  .{extension}
                </span>
              ))}
              <span className="rounded-md border border-brand/20 bg-brand-soft/60 px-2 py-1 font-mono text-[10px] text-brand">
                +30 more
              </span>
            </div>
          </FeatureCard>

          <FeatureCard
            className="md:col-span-2"
            delay={40}
            icon={<LockKeyhole className="size-4" aria-hidden="true" />}
            kicker="03 / Privacy"
            title="Offline by construction."
          >
            No account, no telemetry, no model download. One loopback process and one SQLite
            file answer every query.
            <div className="flex items-end justify-between">
              <span className="font-display text-[2.6rem] leading-none text-brand">0</span>
              <span className="pb-1 font-mono text-[9.5px] uppercase tracking-[0.14em] text-muted-foreground">
                requests
                <br />
                at runtime
              </span>
            </div>
          </FeatureCard>

          <FeatureCard
            className="md:col-span-2"
            delay={80}
            icon={<FolderOpen className="size-4" aria-hidden="true" />}
            kicker="04 / Resilience"
            title="Messy folders are the point."
          >
            Broken symlinks, empty files, odd encodings and permission errors are skipped one at
            a time, each with a reason you can read. A corrupt index reports a clean error, and
            the live watcher ignores its own database, sidecars and hidden folders.
            <div className="flex flex-wrap gap-1.5">
              {["empty_file", "binary_file", "broken_symlink"].map((reason) => (
                <span
                  key={reason}
                  className={cn(
                    "rounded-md border px-2 py-1 font-mono text-[10px]",
                    "border-clay/20 bg-clay/[0.07] text-clay",
                  )}
                >
                  {reason}
                </span>
              ))}
              <span className="rounded-md border border-line/80 bg-paper/60 px-2 py-1 font-mono text-[10px] text-muted-foreground">
                +4
              </span>
            </div>
          </FeatureCard>

          <FeatureCard
            className="md:col-span-2"
            delay={120}
            icon={<ShieldCheck className="size-4" aria-hidden="true" />}
            kicker="05 / Safety"
            title="User text never becomes SQL."
          >
            Every clause is quoted and escaped before FTS5 sees it. Snippets are HTML-escaped
            before a single mark is added.
            <code className="block truncate rounded-md border border-line/80 bg-paper/60 px-2.5 py-2 font-mono text-[10.5px] text-brand">
              MATCH '"ranking" "engine"'
            </code>
          </FeatureCard>
        </div>
      </div>
    </section>
  );
}
