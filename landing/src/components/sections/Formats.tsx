import { AlertCircle, FileCheck2 } from "lucide-react";
import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { FORMAT_GROUPS, SKIP_REASONS } from "@/lib/site";

export function Formats() {
  return (
    <section id="formats" className="relative border-t border-line/80 py-20 sm:py-28">
      <div className="mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid gap-12 lg:grid-cols-[0.95fr_1.05fr] lg:gap-16">
          <div>
            <Reveal>
              <Eyebrow>What gets indexed</Eyebrow>
              <h2 className="mt-4 font-display text-[clamp(2.45rem,4.6vw,3.85rem)] leading-[0.97] tracking-[-0.022em]">
                Your folder is
                <br />
                a mess. <em className="italic text-brand">Good.</em>
              </h2>
              <p className="mt-5 max-w-[45ch] text-[15px] leading-[1.7] text-muted-foreground">
                Real folders are not a clean corpus. MiniSearch reads what it can, converts it to
                text, and keeps going when a file fights back. Nothing is uploaded to a parser
                farm.
              </p>
            </Reveal>

            <Reveal delay={80}>
              <div className="mt-8 divide-y divide-line/70 overflow-hidden rounded-2xl border border-line/90 bg-card">
                {FORMAT_GROUPS.map((group) => (
                  <div
                    key={group.label}
                    className="grid grid-cols-[5.5rem_1fr] gap-3 px-4 py-3.5 sm:grid-cols-[6.5rem_1fr] sm:px-5"
                  >
                    <span className="flex items-center gap-2 text-[12px] font-medium">
                      <FileCheck2 className="size-3.5 text-brand" aria-hidden="true" />
                      {group.label}
                    </span>
                    <span className="flex flex-wrap gap-1">
                      {group.extensions.map((extension) => (
                        <span
                          key={extension}
                          className="rounded border border-line/80 bg-paper/70 px-1.5 py-0.5 font-mono text-[9.5px] text-muted-foreground"
                        >
                          .{extension}
                        </span>
                      ))}
                    </span>
                  </div>
                ))}
              </div>
            </Reveal>

            <Reveal delay={120}>
              <p className="mt-4 flex gap-2 text-[12px] leading-relaxed text-muted-foreground">
                <AlertCircle className="mt-0.5 size-3.5 shrink-0 text-clay" aria-hidden="true" />
                Images and scanned PDFs have no extractable text. They are reported, not silently
                OCR&apos;d or sent to a cloud service.
              </p>
            </Reveal>
          </div>

          <Reveal delay={60}>
            <div className="overflow-hidden rounded-2xl border border-line/90 bg-card">
              <div className="flex items-center justify-between gap-3 border-b border-line/80 bg-paper-deep/60 px-5 py-4">
                <div>
                  <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-muted-foreground">
                    Folder health
                  </p>
                  <h3 className="mt-1 font-display text-[1.6rem] leading-none">
                    Every skip has a reason.
                  </h3>
                </div>
                <span className="rounded-none border border-clay/20 bg-clay/[0.07] px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.1em] text-clay">
                  7 reasons
                </span>
              </div>

              <div className="divide-y divide-line/60">
                {SKIP_REASONS.map((reason) => (
                  <div key={reason.code} className="grid grid-cols-[1.05fr_1.4fr] gap-3 px-5 py-2.5">
                    <code className="truncate font-mono text-[10.5px] text-ink/80">
                      {reason.code}
                    </code>
                    <p className="text-[11.5px] leading-snug text-muted-foreground">
                      {reason.detail}
                    </p>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/80 bg-paper-deep/40 px-5 py-3 font-mono text-[9.5px] text-muted-foreground">
                <span>sample run · 36 scanned · 31 indexed</span>
                <span className="text-clay">5 skipped, explained</span>
              </div>
            </div>

            <div className="mt-4 flex items-start gap-3 rounded-xl border border-brand/15 bg-brand-soft/40 px-4 py-3.5">
              <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-none bg-brand text-paper">
                <svg viewBox="0 0 24 24" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" aria-hidden="true">
                  <path d="m5 12 5 5 9-10" />
                </svg>
              </span>
              <p className="text-[12px] leading-relaxed text-ink/75">
                A UTF-16 note contains NUL bytes in plain ASCII, so the byte order mark is checked
                before the binary sniff. That is why your old notes still show up.
              </p>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
