import { Link } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import { Card, EmptyState, ErrorState, Skeleton, StatusChip } from '../../components/ui';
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
      <Card title="Match candidates">
        <Skeleton label="Loading match candidates" lines={4} />
      </Card>
    );
  }

  if (query.isError) {
    return (
      <Card title="Match candidates">
        <ErrorState
          message="Could not load match candidates."
          onRetry={() => void query.refetch()}
        />
      </Card>
    );
  }

  const candidates = query.data ?? [];

  return (
    <Card title="Match candidates">
      <p className="mb-3 rounded border border-line bg-paper p-2.5 text-xs text-ink-muted">
        Candidates are suggestions. Nothing is shared with the family until verification and
        approval.
      </p>
      {!candidates.length ? (
        <EmptyState
          title="No match candidates yet"
          description="Matching runs automatically once the report has enough details."
        />
      ) : (
        <ul className="space-y-3">
          {candidates.map((cand) => {
            const pct = Math.round(cand.score * 100);
            const fp = cand.found_person;
            return (
              <li key={cand.id} className="space-y-2 rounded border border-line p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold">
                      {fp.ref_no} · {fp.name || 'Name unknown'}
                    </span>
                    <div className="text-xs text-ink-muted">
                      Age {fp.approx_age ?? 'unknown'} · {fp.camp_name}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusChip tone="info">{cand.status.replaceAll('_', ' ')}</StatusChip>
                    <span className="text-sm font-bold">{pct}%</span>
                  </div>
                </div>
                {canLead && (
                  <div>
                    <Link
                      to={`/matches/${cand.id}`}
                      className="text-xs font-medium text-accent-700 underline"
                    >
                      Open match card
                    </Link>
                  </div>
                )}
                <div
                  className="h-2 w-full overflow-hidden rounded bg-paper"
                  role="progressbar"
                  aria-valuenow={pct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label={`Match score ${pct}%`}
                >
                  <div className="h-full bg-accent-700" style={{ width: `${pct}%` }} />
                </div>
                <dl className="space-y-1 text-xs">
                  {Object.entries(cand.factors).map(([key, factor]) => (
                    <div key={key} className="flex flex-wrap justify-between gap-x-2">
                      <dt className="font-medium text-ink-muted">{FACTOR_LABELS[key] ?? key}:</dt>
                      <dd className="text-right">{factor.reason}</dd>
                    </div>
                  ))}
                </dl>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
