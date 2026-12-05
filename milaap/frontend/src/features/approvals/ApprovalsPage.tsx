import { ArrowRight, Clock, MapPin, ShieldCheck, Users } from 'lucide-react';
import { Link } from 'react-router';
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  ScoreRing,
  Skeleton,
  StatusChip,
} from '../../components/ui';
import { formatKarachiTime, minutesSince } from '../../lib/datetime';
import { useEventStream } from '../cases/useEventStream';
import { useApprovals } from './api';

function waitingDuration(iso: string): string {
  const diffMs = Math.max(0, Date.now() - new Date(iso).getTime());
  const mins = Math.floor(diffMs / 60000);
  if (mins < 60) return `${mins}m waiting`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h waiting`;
  return `${Math.floor(hours / 24)}d waiting`;
}

export function ApprovalsPage() {
  useEventStream();
  const query = useApprovals();

  if (query.isLoading) return <Skeleton label="Loading approvals" lines={6} />;
  if (query.isError) {
    return (
      <ErrorState
        message="Could not load pending approvals."
        onRetry={() => void query.refetch()}
      />
    );
  }

  const items = query.data ?? [];

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Coordinator Queue"
        title="Approvals"
        description="Verified matches waiting for coordinator decision (oldest first)."
        actions={
          <Badge tone={items.length > 0 ? 'warn' : 'neutral'} icon={<ShieldCheck className="size-3.5" />}>
            <span className="tabular-nums">{items.length} awaiting decision</span>
          </Badge>
        }
      />
      {!items.length ? (
        <Card>
          <EmptyState
            icon={<ShieldCheck className="size-5 text-ok" />}
            title="No matches awaiting approval"
            description="Verified matches will appear here as soon as a family passes verification."
          />
        </Card>
      ) : (
        <ul className="space-y-3">
          {items.map((item) => {
            const overdue = minutesSince(item.waiting_since) >= 30;
            const underFive = item.reported_age !== null && item.reported_age < 5;
            return (
              <li key={item.id}>
                <Card className="transition-colors hover:border-accent-600/45">
                  <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                    <div className="flex items-start gap-3.5">
                      <ScoreRing score={item.score} size={56} />
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Link
                            to={`/matches/${item.id}`}
                            className="text-base font-semibold text-accent-700 underline underline-offset-2 tabular-nums"
                          >
                            {item.case_no} · {item.reported_name || 'Name unknown'}
                          </Link>
                          {item.reported_age !== null && (
                            <span className="text-sm text-ink-muted tabular-nums">
                              Age {item.reported_age}
                            </span>
                          )}
                          {underFive && (
                            <Badge tone="warn">Under 5</Badge>
                          )}
                        </div>
                        <p className="flex flex-wrap items-center gap-1.5 text-sm text-ink-muted">
                          <span>
                            Matched with{' '}
                            <strong className="text-ink tabular-nums">
                              {item.found_person_ref_no}
                            </strong>{' '}
                            ({item.found_person_name || 'Name unknown'})
                          </span>
                          <span aria-hidden="true">·</span>
                          <span className="inline-flex items-center gap-1">
                            <MapPin aria-hidden="true" className="size-3.5" />
                            {item.camp_name}
                          </span>
                          <span aria-hidden="true">·</span>
                          <span className="font-semibold text-ink tabular-nums">
                            {Math.round(item.score * 100)}%
                          </span>
                        </p>
                        {item.verification_summary && (
                          <p className="text-sm text-ink">{item.verification_summary}</p>
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                      {item.verification_grade && (
                        <StatusChip status={item.verification_grade} />
                      )}
                      {item.needs_second_approval && (
                        <StatusChip tone="warn" icon={<Users className="size-3.5" />}>
                          Needs a second coordinator ({item.approvals_count}/2)
                        </StatusChip>
                      )}
                      <span
                        title={formatKarachiTime(item.waiting_since)}
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium tabular-nums ${
                          overdue ? 'bg-warn-soft text-warn' : 'bg-stone/70 text-ink-muted'
                        }`}
                      >
                        <Clock aria-hidden="true" className="size-3" />
                        {waitingDuration(item.waiting_since)}
                      </span>
                      <Link
                        to={`/matches/${item.id}`}
                        className="inline-flex min-h-10 items-center gap-1.5 rounded-[10px] bg-accent-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-accent-700"
                      >
                        Open match card
                        <ArrowRight aria-hidden="true" className="size-4" />
                      </Link>
                    </div>
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
