import { Nav } from "@/components/Nav";
import { Hero } from "@/components/Hero";
import { Demo } from "@/components/sections/Demo";
import { StatsBand } from "@/components/sections/StatsBand";
import { Features } from "@/components/Features";
import { ArchiveBand } from "@/components/sections/ArchiveBand";
import { Evidence } from "@/components/sections/Evidence";
import { Formats } from "@/components/sections/Formats";
import { UnderTheHood } from "@/components/sections/UnderTheHood";
import { Downloads } from "@/components/sections/Downloads";
import { Faq } from "@/components/sections/Faq";
import { Footer } from "@/components/Footer";

export default function App() {
  return (
    <div className="relative min-h-screen overflow-x-clip bg-paper text-ink">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:bg-ink focus:px-4 focus:py-2 focus:text-[11px] focus:uppercase focus:tracking-[0.14em] focus:text-paper"
      >
        Skip to content
      </a>

      <Nav />

      <main id="main">
        <Hero />
        <Demo />
        <StatsBand />
        <Features />
        <ArchiveBand />
        <Evidence />
        <Formats />
        <UnderTheHood />
        <Downloads />
        <Faq />
      </main>

      <Footer />
    </div>
  );
}
