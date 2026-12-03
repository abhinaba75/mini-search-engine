import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Reveal } from "@/components/Reveal";
import { Eyebrow } from "@/components/Eyebrow";
import { FAQS, REPO } from "@/lib/site";

export function Faq() {
  return (
    <section id="faq" className="relative border-t border-line/80 py-20 sm:py-28">
      <div className="mx-auto max-w-[1240px] px-5 sm:px-8">
        <div className="grid gap-10 lg:grid-cols-[0.85fr_1.15fr] lg:gap-16">
          <Reveal>
            <div className="lg:sticky lg:top-[132px]">
              <Eyebrow>Straight answers</Eyebrow>
              <h2 className="mt-4 font-display text-[clamp(2.45rem,4.6vw,3.85rem)] leading-[0.97] tracking-[-0.022em]">
                The limits,
                <br />
                <em className="italic text-brand">in writing.</em>
              </h2>
              <p className="mt-5 max-w-[38ch] text-[15px] leading-[1.7] text-muted-foreground">
                A search engine is defined as much by what it refuses to do. If something here
                sounds like a dealbreaker, the source is open and the next step is a good pull
                request.
              </p>
              <a
                href={REPO}
                target="_blank"
                rel="noreferrer"
                className="mt-5 inline-flex items-center gap-1 text-[13px] text-brand underline decoration-brand/30 underline-offset-4 hover:decoration-brand"
              >
                Read the specification
                <span aria-hidden="true">↗</span>
              </a>
            </div>
          </Reveal>

          <Reveal delay={80}>
            <div className="rounded-2xl border border-line/90 bg-card px-5 sm:px-6">
              <Accordion type="single" collapsible className="w-full">
                {FAQS.map((faq, index) => (
                  <AccordionItem
                    key={faq.q}
                    value={`item-${index}`}
                    className="border-line/70 last:border-0"
                  >
                    <AccordionTrigger className="gap-4 py-4 text-left text-[10.5px] font-medium uppercase leading-snug tracking-[0.1em] hover:no-underline">
                      {faq.q}
                    </AccordionTrigger>
                    <AccordionContent className="pb-4 pr-6 text-[12px] leading-[1.7] text-muted-foreground">
                      {faq.a}
                    </AccordionContent>
                  </AccordionItem>
                ))}
              </Accordion>
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
