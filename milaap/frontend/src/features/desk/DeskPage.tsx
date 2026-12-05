import {
  AlertTriangle,
  CalendarCheck2,
  Clock,
  HeartHandshake,
  Inbox,
  ShieldCheck,
} from 'lucide-react';
import { Link } from 'react-router';
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  KpiTile,
  PageHeader,
  Skeleton,
} from '../../components/ui';
import { formatKarachiTime, formatRelativeTime, minutesSince } from '../../lib/datetime';
import { useReunifications } from '../approvals/api';
import type { ReunificationSummary } from '../approvals/types';
import { useCases, useCaseSummary } from '../cases/api';
import { CaseStatusChip } from '../cases/status';
import type { CaseSummary } from '../cases/types';
import { useEventStream } from '../cases/useEventStream';

function Lane({
  title,
  items,
  count,
  warnMinutes = 30,
  dangerAccent = false,
}: {
  title: string;
  items: CaseSummary[];
  count: number;
  warnMinutes?: number;
  dangerAccent?: boolean;
}) {
  return (
    <Card
      title={`${title} (${count})`}
      className={dangerAccent && count > 0 ? 'border-danger/35' : undefined}
    >
      {items.length ? (
        <ul className="space-y-2.5">
          {items.map((item) => {
            const mins = minutesSince(item.updated_at);
            const overdue = mins >= warnMinutes;
            return (
              <li
                key={item.id}
                className="rounded-xl border border-line bg-paper/55 p-3 transition-colors hover:border-accent-600/40 hover:bg-surface"
              >
                <div className="flex items-start justify-between gap-2">
                  <Link
                    className="font-semibold text-accent-700 underline underline-offset-2 tabular-nums"
                    to={`/cases/${item.id}`}
                  >
                    {item.case_no} · {item.name || 'Name unknown'}
                  </Link>
                  <span
                    title={formatKarachiTime(item.updated_at)}
                    className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium tabular-nums ${
                      overdue ? 'bg-warn-soft text-warn' : 'bg-stone/70 text-ink-muted'
                    }`}
                  >
                    <Clock aria-hidden="true" className="size-3" />
                    {formatRelativeTime(item.updated_at)}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
                  <span>{item.origin || 'Origin unknown'}</span>
                  <CaseStatusChip status={item.status} />
                </div>
              </li>
            );
          })}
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
        <ul className="space-y-2.5">
          {items.slice(0, 8).map((r) => (
            <li
              key={r.id}
              className="rounded-xl border border-accent-100 bg-accent-50/45 p-3 transition-colors hover:bg-accent-50"
            >
              <div className="flex items-start justify-between gap-2">
                <Link
                  className="font-semibold text-accent-700 underline underline-offset-2 tabular-nums"
                  to={`/found/${r.found_person_id}`}
                >
                  {r.found_person_ref_no} · {r.case_no}
                </Link>
                <Badge tone="human" icon={<CalendarCheck2 className="size-3" />}>
                  {new Date(r.meet_at).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </Badge>
              </div>
              <p className="mt-1.5 text-xs text-ink-muted">
                {r.camp_name} · {r.case_name || r.found_person_name || 'Scheduled pickup'}
              </p>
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
  const byStatus = summary.data?.by_status ?? {};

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

  const awaitingTotal = byStatus.awaiting_approval ?? awaitingApproval.length;
  const escalatedTotal = byStatus.escalated ?? needsPerson.length;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Live Operations Desk"
        title="Desk"
        description="Urgent family reports and current work, ordered by action priority."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {escalatedTotal > 0 && (
              <Badge tone="danger" icon={<AlertTriangle className="size-3.5" />}>
                {escalatedTotal} escalated
              </Badge>
            )}
            <span
              role="status"
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                live === 'live'
                  ? 'border-ok/25 bg-ok-soft text-ok'
                  : 'border-warn/30 bg-warn-soft text-warn'
              }`}
            >
              <span aria-hidden="true">●</span>
              {live === 'live' ? 'Live' : 'Reconnecting…'}
            </span>
          </div>
        }
      />

      {/* Glanceable KPI Strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <KpiTile
          label="New reports today"
          value={summary.data?.created_today ?? 0}
          hint="SMS and camp walk-ins"
          icon={<Inbox className="size-4" />}
          to="/cases"
        />
        <KpiTile
          label="Awaiting approval"
          value={awaitingTotal}
          hint="Verified matches ready for decision"
          icon={<ShieldCheck className="size-4" />}
          tone={awaitingTotal > 0 ? 'warn' : 'neutral'}
          to="/approvals"
        />
        <KpiTile
          label="Reunifications today"
          value={reunificationsToday.length}
          hint="Camp desk pickups scheduled"
          icon={<CalendarCheck2 className="size-4" />}
          tone={reunificationsToday.length > 0 ? 'accent' : 'neutral'}
        />
        <KpiTile
          label="Reunited today"
          value={reunitedToday.length}
          hint="Completed handovers today"
          icon={<HeartHandshake className="size-4" />}
          tone={reunitedToday.length > 0 ? 'ok' : 'neutral'}
        />
      </div>

      {/* Urgency Lanes */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Lane
          title="Awaiting approval"
          items={awaitingApproval.slice(0, 8)}
          count={awaitingApproval.length}
          warnMinutes={15}
        />
        <ReunificationsLane items={reunificationsToday} />
        <Lane
          title="Needs a person"
          items={needsPerson.slice(0, 8)}
          count={needsPerson.length}
          warnMinutes={15}
          dangerAccent
        />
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
