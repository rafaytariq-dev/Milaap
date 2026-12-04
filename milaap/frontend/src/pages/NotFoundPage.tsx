import { Link } from 'react-router';

export function NotFoundPage() {
  return (
    <div className="flex flex-col gap-4 py-8">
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
    </div>
  );
}
