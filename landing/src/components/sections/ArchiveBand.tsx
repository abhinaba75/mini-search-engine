export function ArchiveBand() {
  return (
    <section className="group relative h-[46vh] min-h-[320px] overflow-hidden bg-ink">
      <img
        src="/images/archive.jpg"
        alt="An open notebook, fountain pen and blank cards arranged on a pale desk"
        loading="lazy"
        className="editorial-image absolute inset-0 size-full object-cover"
      />
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-gradient-to-r from-black/65 via-black/25 to-transparent"
      />

      <div className="relative mx-auto flex h-full max-w-[1440px] items-end px-5 pb-9 sm:items-center sm:px-10 sm:pb-0">
        <div className="max-w-[36ch]">
          <p className="font-mono text-[8.5px] uppercase tracking-[0.24em] text-paper/60">
            The archive
          </p>
          <p className="font-display mt-3 text-[clamp(2rem,4.4vw,3.7rem)] leading-[0.94] text-paper">
            Your notes are already yours.
          </p>
          <p className="mt-3 max-w-[38ch] text-[12.5px] leading-relaxed text-paper/70">
            Search should be too. Everything is read, ranked and stored on your machine — one
            SQLite file, no cloud, no account.
          </p>
        </div>
      </div>
    </section>
  );
}
