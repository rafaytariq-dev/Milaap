import { ArrowLeft, Compass } from 'lucide-react';
import { Link } from 'react-router';
import { Card } from '../components/ui';

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-md py-12">
      <Card>
        <div className="flex flex-col items-center gap-3 text-center">
          <span className="flex size-12 items-center justify-center rounded-full bg-accent-50 text-accent-700">
            <Compass aria-hidden="true" className="size-6" />
          </span>
          <h1 className="text-2xl font-semibold text-ink">Page not found</h1>
          <p className="text-sm text-ink-muted">There is nothing at this address.</p>
          <Link
            to="/"
            className="mt-2 inline-flex min-h-10 items-center gap-2 rounded-[10px] bg-accent-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-accent-700"
          >
            <ArrowLeft aria-hidden="true" className="size-4" />
            Back to the start page
          </Link>
        </div>
      </Card>
    </div>
  );
}
