import { Link } from 'react-router';

export function NotFoundPage() {
  return (
    <main className="mx-auto flex min-h-svh max-w-2xl flex-col gap-4 px-4 py-12 sm:px-6 sm:py-20">
      <p className="text-xs font-semibold tracking-[0.2em] text-accent-700">MILAAP</p>
      <h1 className="text-3xl font-semibold">Page not found</h1>
      <p className="text-ink-muted">There is nothing at this address.</p>
      <p>
        <Link
          to="/"
          className="font-medium text-accent-700 underline underline-offset-4 hover:text-accent-600"
        >
          Back to the start page
        </Link>
      </p>
    </main>
  );
}
