import { useState } from 'react';
import { Button, Card, EmptyState, ErrorState, Skeleton, StatusChip } from '../../components/ui';
import { useAdminSystem, useHealthCheck, useRetryDeadJob, useRunPurgeNow } from './api';

export function SystemPanel() {
  const sys = useAdminSystem();
  const health = useHealthCheck(false);
  const deepHealth = useHealthCheck(true);
  const retryJob = useRetryDeadJob();
  const purgeNow = useRunPurgeNow();
  const [purgeResult, setPurgeResult] = useState<string | null>(null);

  if (sys.isLoading || health.isLoading) {
    return <Skeleton label="Loading system status" lines={8} />;
  }
  if (sys.isError || !sys.data) {
    return (
      <ErrorState
        message="Could not load system operations."
        onRetry={() => {
          void sys.refetch();
        }}
      />
    );
  }

  const data = sys.data;
  const h = deepHealth.data ?? health.data;

  return (
    <div className="space-y-5">
      {data.scripted_mode && (
        <p
          role="status"
          className="rounded border border-warn bg-amber-50 p-3 text-sm font-medium text-warn"
        >
          Scripted demo model — not live AI
        </p>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card
          title="Service health"
          actions={
            <Button
              variant="secondary"
              loading={deepHealth.isFetching}
              onClick={() => {
                void deepHealth.refetch();
              }}
            >
              Check model now
            </Button>
          }
        >
          {h ? (
            <dl className="grid grid-cols-2 gap-2 text-sm">
              <dt className="text-ink-muted">Database</dt>
              <dd>
                <StatusChip tone={h.database.ok ? 'ok' : 'danger'}>
                  {h.database.ok ? `OK (${h.database.latency_ms ?? 0} ms)` : 'Error'}
                </StatusChip>
              </dd>
              <dt className="text-ink-muted">Model</dt>
              <dd>
                {h.llm.provider} ({h.llm.model ?? 'default'})
                {h.llm.reachable !== null && (
                  <span className="ml-2">
                    <StatusChip tone={h.llm.reachable ? 'ok' : 'danger'}>
                      {h.llm.reachable ? 'Reachable' : 'Unreachable'}
                    </StatusChip>
                  </span>
                )}
              </dd>
              <dt className="text-ink-muted">SMS gateway</dt>
              <dd>{h.sms_gateway.configured ? 'Configured' : 'Test mode'}</dd>
              <dt className="text-ink-muted">Worker</dt>
              <dd>
                {h.worker.enabled ? 'Enabled' : 'Disabled'} ·{' '}
                {h.worker.last_heartbeat
                  ? `Heartbeat ${new Date(h.worker.last_heartbeat).toLocaleTimeString()}`
                  : 'No heartbeat yet'}
              </dd>
            </dl>
          ) : (
            <p className="text-sm text-ink-muted">Health details unavailable.</p>
          )}
        </Card>

        <Card title="Agent activity today">
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <dt className="text-ink-muted">Tokens today / budget</dt>
            <dd>
              {data.agent_activity_today.tokens_today.toLocaleString()} /{' '}
              {data.agent_activity_today.daily_token_budget.toLocaleString()}
            </dd>
            <dt className="text-ink-muted">Fallbacks</dt>
            <dd>{data.agent_activity_today.fallback_count}</dd>
            <dt className="text-ink-muted">Median duration</dt>
            <dd>
              {data.agent_activity_today.median_duration_ms !== null
                ? `${data.agent_activity_today.median_duration_ms} ms`
                : '—'}
            </dd>
            <dt className="text-ink-muted">Circuit breaker</dt>
            <dd>
              <StatusChip tone={data.agent_activity_today.circuit_open ? 'warn' : 'ok'}>
                {data.agent_activity_today.circuit_open
                  ? `Open (${data.agent_activity_today.circuit_reason ?? 'fallback active'})`
                  : 'Closed'}
              </StatusChip>
            </dd>
          </dl>
          {Object.keys(data.agent_activity_today.runs_by_agent_status).length > 0 && (
            <div className="mt-3 border-t border-line pt-2 text-xs">
              {Object.entries(data.agent_activity_today.runs_by_agent_status).map(
                ([agent, counts]) => (
                  <p key={agent}>
                    <strong className="capitalize">{agent}:</strong>{' '}
                    {Object.entries(counts)
                      .map(([st, c]) => `${st} (${c})`)
                      .join(', ')}
                  </p>
                ),
              )}
            </div>
          )}
        </Card>
      </div>

      <Card title="Job queue">
        <div className="mb-4 flex flex-wrap gap-3 text-sm">
          {Object.entries(data.jobs_by_status).map(([st, count]) => (
            <StatusChip
              key={st}
              tone={st === 'dead' && count > 0 ? 'danger' : st === 'running' ? 'info' : 'ok'}
            >
              {st}: {count}
            </StatusChip>
          ))}
        </div>
        <h3 className="mb-2 text-sm font-semibold">Dead jobs</h3>
        {!data.dead_jobs.length ? (
          <EmptyState
            title="No dead jobs"
            description="Failed jobs that exhaust retries appear here."
          />
        ) : (
          <ul className="space-y-2 text-sm">
            {data.dead_jobs.map((job) => (
              <li
                key={job.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-line p-2.5"
              >
                <div>
                  <span className="font-medium">{job.type}</span> · attempts: {job.attempts}
                  {job.last_error && <p className="text-xs text-danger">{job.last_error}</p>}
                </div>
                <Button
                  variant="secondary"
                  loading={retryJob.isPending}
                  onClick={() => {
                    void retryJob.mutateAsync(job.id);
                  }}
                >
                  Retry
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card
        title="Privacy retention purge"
        actions={
          <Button
            variant="secondary"
            loading={purgeNow.isPending}
            onClick={() => {
              void purgeNow.mutateAsync().then((counts) => {
                setPurgeResult(
                  `Purged ${counts.reports_purged ?? 0} report(s) and ${counts.found_persons_purged ?? 0} found-person record(s).`,
                );
              });
            }}
          >
            Run now
          </Button>
        }
      >
        {purgeResult && (
          <p role="status" className="mb-2 rounded bg-accent-50 p-2 text-sm text-accent-700">
            {purgeResult}
          </p>
        )}
        <p className="text-sm text-ink-muted">
          Last run:{' '}
          {data.privacy_purge.last_run_at
            ? new Date(data.privacy_purge.last_run_at).toLocaleString()
            : 'Never'}
        </p>
        {data.privacy_purge.last_counts && (
          <p className="mt-1 text-xs text-ink-muted">
            {Object.entries(data.privacy_purge.last_counts)
              .map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v}`)
              .join(' · ')}
          </p>
        )}
      </Card>
    </div>
  );
}
