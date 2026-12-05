import { ArrowUpRight, MapPin, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import {
  Callout,
  Card,
  EmptyState,
  ErrorState,
  ScoreBar,
  ScoreRing,
  Skeleton,
  StatusChip,
} from '../../components/ui';
import { useCaseCandidates } from './api';

const FACTOR_LABELS: Record<string, string> = {
  name: 'Name',
  age: 'Age',
  sex: 'Sex',
  origin: 'Origin',
  appearance: 'Appearance',
};

export function MatchCandidates({ caseId }: { caseId: string }) {
  const { user } = useAuth();
  const canLead = user?.role !== 'volunteer';
  const query = useCaseCandidates(caseId);

  if (query.isLoading) {
    return (
      <Card title="Possible matches">
        <Skeleton label="Loading match candidates" lines={4} />
      </Card>
    );
  }

  if (query.isError) {
    return (
      <Card title="Possible matches">
        <ErrorState
          message="Could not load match candidates."
          onRetry={() => void query.refetch()}
        />
      </Card>
    );
  }

  const candidates = query.data ?? [];

  return (
    <Card title="Possible matches" subtitle="Deterministic camp comparison">
      <Callout tone="privacy" className="mb-4">
        Candidates are suggestions. Nothing is shared with the family until verification and
        approval.
      </Callout>
      {!candidates.length ? (
        <EmptyState
          title="No possible matches yet"
          description="Matching runs automatically once the report has enough details."
        />
      ) : (
        <ul className="space-y-3">
          {candidates.map((cand) => {
            const fp = cand.found_person;
            return (
              <li
                key={cand.id}
                className="space-y-3 rounded-xl border border-line bg-paper/45 p-3.5"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <ScoreRing score={cand.score} size={52} />
                    <div>
                      <p className="font-semibold text-ink tabular-nums">
                        {fp.ref_no} · {fp.name || 'Name unknown'}
                      </p>
                      <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-ink-muted">
                        <span>Age {fp.approx_age ?? 'unknown'}</span>
                        <span aria-hidden="true">·</span>
                        <span className="inline-flex items-center gap-1">
                          <MapPin aria-hidden="true" className="size-3" />
                          {fp.camp_name}
                        </span>
                      </p>
                    </div>
                  </div>
                  <StatusChip status={cand.status} />
                </div>

                <ScoreBar score={cand.score} />

                <dl className="space-y-1.5 rounded-lg border border-line bg-surface p-2.5 text-xs">
                  {Object.entries(cand.factors).map(([key, factor]) => (
                    <div key={key} className="flex flex-wrap justify-between gap-x-2">
                      <dt className="font-medium text-ink-muted">{FACTOR_LABELS[key] ?? key}:</dt>
                      <dd className="text-right text-ink">{factor.reason}</dd>
                    </div>
                  ))}
                </dl>

                {canLead && (
                  <Link
                    to={`/matches/${cand.id}`}
                    className="inline-flex min-h-10 w-full items-center justify-center gap-1.5 rounded-[10px] border border-accent-100 bg-accent-50 px-3 py-2 text-xs font-semibold text-accent-700 transition-colors hover:bg-accent-100"
                  >
                    <ShieldCheck aria-hidden="true" className="size-3.5" />
                    Open match card
                    <ArrowUpRight aria-hidden="true" className="size-3.5" />
                  </Link>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
