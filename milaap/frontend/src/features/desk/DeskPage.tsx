import { Link } from 'react-router';
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from '../../components/ui';
import { useReunifications } from '../approvals/api';
import type { ReunificationSummary } from '../approvals/types';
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

function ReunificationsLane({ items }: { items: ReunificationSummary[] }) {
  return (
    <Card title={`Reunifications today (${items.length})`}>
      {items.length ? (
        <ul className="space-y-2">
          {items.slice(0, 8).map((r) => (
            <li key={r.id}>
              <Link
                className="font-medium text-accent-700 underline"
                to={`/found/${r.found_person_id}`}
              >
                {r.found_person_ref_no} · {r.case_no}
              </Link>
              <div className="text-sm text-ink-muted">
                {r.camp_name} ·{' '}
                {new Date(r.meet_at).toLocaleTimeString([], {
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          title="No pickups scheduled today"
          description="Approved reunifications scheduled for today appear here."
        />
      )}
    </Card>
  );
}

export function DeskPage() {
  const live = useEventStream();
  const summary = useCaseSummary();
  const recent = useCases({ page_size: 50 });
  const reunifications = useReunifications({ status: 'scheduled' });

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

  const today = new Date().toDateString();
  const items = recent.data?.data ?? [];
  const awaitingApproval = items.filter((item) => item.status === 'awaiting_approval');
  const reunificationsToday = (reunifications.data ?? []).filter(
    (r) => new Date(r.meet_at).toDateString() === today,
  );
  const needsPerson = items.filter((item) => item.status === 'escalated');
  const possibleMatches = items.filter((item) => item.status === 'candidate_found');
  const fresh = items.filter((item) => ['received', 'needs_info'].includes(item.status));
  const active = items.filter((item) =>
    ['searching', 'no_match_watching', 'verifying', 'reunification_sent'].includes(item.status),
  );
  const reunitedToday = items.filter(
    (item) => item.status === 'reunited' && new Date(item.updated_at).toDateString() === today,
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
        <Lane
          title="Awaiting approval"
          items={awaitingApproval.slice(0, 8)}
          count={awaitingApproval.length}
        />
        <ReunificationsLane items={reunificationsToday} />
        <Lane title="Needs a person" items={needsPerson.slice(0, 8)} count={needsPerson.length} />
        <Lane
          title="Possible matches"
          items={possibleMatches.slice(0, 8)}
          count={possibleMatches.length}
        />
        <Lane title="New reports" items={fresh.slice(0, 8)} count={fresh.length} />
        <Lane title="In progress" items={active.slice(0, 8)} count={active.length} />
        <Lane
          title="Reunited today"
          items={reunitedToday.slice(0, 8)}
          count={reunitedToday.length}
        />
      </div>
    </div>
  );
}
