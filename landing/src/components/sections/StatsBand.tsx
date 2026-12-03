import { STATS } from "@/lib/site";

export function StatsBand() {
  return (
    <section aria-label="MiniSearch at a glance" className="bg-ink text-paper">
      <div className="mx-auto max-w-[1440px] px-5 sm:px-10">
        <div className="grid grid-cols-2 gap-px bg-paper/15 md:grid-cols-4">
          {STATS.map((stat) => (
            <div key={stat.label} className="bg-ink px-4 py-8 sm:px-6 sm:py-10">
              <p className="font-display text-[2.4rem] leading-none sm:text-[3rem]">
                {stat.value}
              </p>
              <p className="mt-2 max-w-[18ch] font-mono text-[8.5px] uppercase leading-relaxed tracking-[0.14em] text-paper/50">
                {stat.label}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
