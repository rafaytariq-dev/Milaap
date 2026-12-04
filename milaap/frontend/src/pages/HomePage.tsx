import { SystemStatus } from '../components/SystemStatus';

export function HomePage() {
  return (
    <main className="mx-auto flex min-h-svh max-w-2xl flex-col gap-8 px-4 py-12 sm:px-6 sm:py-20">
      <header>
        <p className="text-xs font-semibold tracking-[0.2em] text-accent-700">MILAAP</p>
        <h1 className="mt-3 text-3xl leading-tight font-semibold text-balance sm:text-4xl">
          Reuniting families, verified before anyone is told.
        </h1>
        <p className="mt-4 text-ink-muted">
          This is the project foundation: the case desk for coordinators arrives in the next
          iteration. Below is the live status of the system it will run on.
        </p>
      </header>
      <SystemStatus />
    </main>
  );
}
