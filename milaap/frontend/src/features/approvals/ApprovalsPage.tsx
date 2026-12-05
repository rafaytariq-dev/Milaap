import { Link } from 'react-router';
import {
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatusChip,
  type StatusTone,
} from '../../components/ui';
import { useEventStream } from '../cases/useEventStream';
import { useApprovals } from './api';
import type { VerificationResult } from './types';

const gradeTone: Record<VerificationResult, StatusTone> = {
  match: 'ok',
  partial: 'warn',
  no_match: 'danger',
  expired: 'danger',
  pending: 'info',
};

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
        title="Approvals"
        description="Verified matches waiting for coordinator decision (oldest first)."
      />
      {!items.length ? (
        <Card>
          <EmptyState
            title="No matches awaiting approval"
            description="Verified matches will appear here as soon as a family passes verification."
          />
        </Card>
      ) : (
        <ul className="space-y-3">
          {items.map((item) => (
            <li key={item.id}>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/matches/${item.id}`}
                        className="font-semibold text-accent-700 underline"
                      >
                        {item.case_no} · {item.reported_name || 'Name unknown'}
                      </Link>
                      {item.reported_age !== null && (
                        <span className="text-sm text-ink-muted">Age {item.reported_age}</span>
                      )}
                    </div>
                    <p className="text-sm text-ink-muted">
                      Matched with <strong>{item.found_person_ref_no}</strong> (
                      {item.found_person_name || 'Name unknown'}) at {item.camp_name} ·{' '}
                      {Math.round(item.score * 100)}%
                    </p>
                    {item.verification_summary && (
                      <p className="text-sm">{item.verification_summary}</p>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {item.verification_grade && (
                      <StatusChip tone={gradeTone[item.verification_grade]}>
                        {item.verification_grade.replace('_', ' ')}
                      </StatusChip>
                    )}
                    {item.needs_second_approval && (
                      <StatusChip tone="warn">
                        Needs a second coordinator ({item.approvals_count}/2)
                      </StatusChip>
                    )}
                    <span className="text-xs text-ink-muted">
                      {waitingDuration(item.waiting_since)}
                    </span>
                    <Link
                      to={`/matches/${item.id}`}
                      className="rounded-md bg-accent-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-800"
                    >
                      Open match card
                    </Link>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
