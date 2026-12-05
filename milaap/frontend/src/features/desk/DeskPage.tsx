import { Link } from 'react-router';
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from '../../components/ui';
import { useCases, useCaseSummary } from '../cases/api';
import { CaseStatusChip } from '../cases/status';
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
                {item.origin || 'Origin unknown'} · <CaseStatusChip status={item.status} />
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
  const fresh = items.filter((item) => ['received', 'needs_info'].includes(item.status));
  const possibleMatches = items.filter((item) => item.status === 'candidate_found');
  const needsPerson = items.filter((item) =>
    ['escalated', 'awaiting_approval'].includes(item.status),
  );
  const active = items.filter(
    (item) =>
      ![
        'closed',
        'reunited',
        'received',
        'needs_info',
        'candidate_found',
        'escalated',
        'awaiting_approval',
      ].includes(item.status),
  );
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
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Lane title="New reports" items={fresh.slice(0, 8)} count={fresh.length} />
        <Lane
          title="Possible matches"
          items={possibleMatches.slice(0, 8)}
          count={possibleMatches.length}
        />
        <Lane title="Needs a person" items={needsPerson.slice(0, 8)} count={needsPerson.length} />
        <Lane title="In progress" items={active.slice(0, 8)} count={active.length} />
        <Lane title="Closed today" items={closed.slice(0, 8)} count={closed.length} />
      </div>
    </div>
  );
}
