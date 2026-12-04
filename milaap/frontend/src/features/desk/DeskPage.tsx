import { Link } from 'react-router';
import {
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatusChip,
} from '../../components/ui';
import { useCases, useCaseSummary } from '../cases/api';
import { useEventStream } from '../cases/useEventStream';
import type { CaseSummary } from '../cases/types';

function Lane({ title, items, count }: { title: string; items: CaseSummary[]; count: number }) {
  return (
    <Card title={`${title} (${count})`}>
      {items.length ? (
        <ul className="space-y-2">
          {items.map((item) => (
            <li key={item.id}>
              <Link className="font-medium text-accent-700 underline" to={`/cases/${item.id}`}>
                {item.case_no} · {item.name || 'Name unknown'}
              </Link>
              <div className="text-sm text-ink-muted">
                {item.origin || 'Origin unknown'} ·{' '}
                <StatusChip tone="neutral">{item.status.replaceAll('_', ' ')}</StatusChip>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title="Nothing here" description="Cases will appear here automatically." />
      )}
    </Card>
  );
}

export function DeskPage() {
  const live = useEventStream();
  const summary = useCaseSummary();
  const recent = useCases({ page_size: 50 });
  if (summary.isLoading || recent.isLoading) return <Skeleton label="Loading desk" lines={6} />;
  if (summary.isError || recent.isError)
    return (
      <ErrorState
        message="Could not load the case desk."
        onRetry={() => {
          void summary.refetch();
          void recent.refetch();
        }}
      />
    );
  const items = recent.data?.data ?? [];
  const active = items.filter((item) => !['closed', 'reunited'].includes(item.status));
  const fresh = items.filter((item) => ['received', 'needs_info'].includes(item.status));
  const closed = items.filter(
    (item) =>
      item.status === 'closed' &&
      new Date(item.updated_at).toDateString() === new Date().toDateString(),
  );
  return (
    <div className="space-y-6">
      <PageHeader
        title="Desk"
        description="Urgent family reports and current work."
        actions={
          <span role="status" className="text-sm">
            ● {live === 'live' ? 'Live' : 'Reconnecting…'}
          </span>
        }
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <Lane title="New reports" items={fresh.slice(0, 8)} count={fresh.length} />
        <Lane title="In progress" items={active.slice(0, 8)} count={active.length} />
        <Lane title="Closed today" items={closed.slice(0, 8)} count={closed.length} />
      </div>
    </div>
  );
}
