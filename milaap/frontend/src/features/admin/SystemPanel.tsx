import { Cpu, Database, MessageSquare, RefreshCw, Shield, Trash2 } from 'lucide-react';
import { useState } from 'react';
import {
  Button,
  Callout,
  Card,
  EmptyState,
  ErrorState,
  KpiTile,
  ScoreBar,
  Skeleton,
  StatusChip,
} from '../../components/ui';
import { formatKarachiTime, formatRelativeTime } from '../../lib/datetime';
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
  const budgetPct =
    data.agent_activity_today.daily_token_budget > 0
      ? data.agent_activity_today.tokens_today / data.agent_activity_today.daily_token_budget
      : 0;

  return (
    <div className="space-y-5">
      {data.scripted_mode && (
        <Callout tone="warn" role="status">
          Scripted demo model — not live AI
        </Callout>
      )}

      {h && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <KpiTile
            label="Database"
            value={h.database.ok ? `${h.database.latency_ms ?? 0} ms` : 'Error'}
            hint={h.database.ok ? 'Connected' : 'Unavailable'}
            tone={h.database.ok ? 'ok' : 'danger'}
            icon={<Database className="size-4" />}
          />
          <KpiTile
            label="Language model"
            value={h.llm.provider}
            hint={h.llm.model ?? 'default'}
            tone={h.llm.reachable === false ? 'danger' : 'agent'}
            icon={<Cpu className="size-4" />}
          />
          <KpiTile
            label="SMS gateway"
            value={h.sms_gateway.configured ? 'Live' : 'Test mode'}
            hint={h.sms_gateway.test_page_enabled ? 'Test phone enabled' : 'Gateway only'}
            tone={h.sms_gateway.configured ? 'ok' : 'warn'}
            icon={<MessageSquare className="size-4" />}
          />
          <KpiTile
            label="Worker"
            value={h.worker.enabled ? 'Active' : 'Paused'}
            hint={
              h.worker.last_heartbeat
                ? `Heartbeat ${formatRelativeTime(h.worker.last_heartbeat)}`
                : 'No heartbeat yet'
            }
            tone={h.worker.enabled ? 'accent' : 'warn'}
            icon={<RefreshCw className="size-4" />}
          />
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card
          title="Service health"
          actions={
            <Button
              variant="secondary"
              size="sm"
              icon={<RefreshCw className="size-3.5" />}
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
            <dl className="grid grid-cols-2 gap-2.5 text-sm">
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
              <dd className="tabular-nums">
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
          <div className="mb-3 space-y-1">
            <div className="flex items-center justify-between text-xs text-ink-muted">
              <span>Daily token budget</span>
              <span className="font-medium text-ink tabular-nums">
                {data.agent_activity_today.tokens_today.toLocaleString()} /{' '}
                {data.agent_activity_today.daily_token_budget.toLocaleString()}
              </span>
            </div>
            <ScoreBar score={budgetPct} label="Daily token usage" />
          </div>

          <dl className="grid grid-cols-2 gap-2 text-sm">
            <dt className="text-ink-muted">Fallbacks</dt>
            <dd className="tabular-nums">{data.agent_activity_today.fallback_count}</dd>
            <dt className="text-ink-muted">Median duration</dt>
            <dd className="tabular-nums">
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
            <div className="mt-3 border-t border-line pt-2.5 text-xs text-ink-muted">
              {Object.entries(data.agent_activity_today.runs_by_agent_status).map(
                ([agent, counts]) => (
                  <p key={agent}>
                    <strong className="text-ink capitalize">{agent}:</strong>{' '}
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
        <div className="mb-4 flex flex-wrap gap-2 text-sm">
          {Object.entries(data.jobs_by_status).map(([st, count]) => (
            <StatusChip
              key={st}
              tone={st === 'dead' && count > 0 ? 'danger' : st === 'running' ? 'info' : 'ok'}
            >
              {st}: {count}
            </StatusChip>
          ))}
        </div>
        <h3 className="mb-2 text-sm font-semibold text-ink">Dead jobs</h3>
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
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-paper/50 p-3"
              >
                <div>
                  <span className="font-medium text-ink">{job.type}</span> · attempts:{' '}
                  <span className="tabular-nums">{job.attempts}</span>
                  {job.last_error && <p className="text-xs text-danger">{job.last_error}</p>}
                </div>
                <Button
                  variant="secondary"
                  size="sm"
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
        title={
          <span className="inline-flex items-center gap-2">
            <Shield aria-hidden="true" className="size-4 text-accent-700" />
            Privacy retention purge
          </span>
        }
        actions={
          <Button
            variant="secondary"
            size="sm"
            icon={<Trash2 className="size-3.5" />}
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
          <Callout tone="ok" role="status" className="mb-3">
            {purgeResult}
          </Callout>
        )}
        <p className="text-sm text-ink-muted">
          Last run:{' '}
          <span
            className="font-medium text-ink"
            title={
              data.privacy_purge.last_run_at
                ? formatKarachiTime(data.privacy_purge.last_run_at)
                : undefined
            }
          >
            {data.privacy_purge.last_run_at
              ? formatRelativeTime(data.privacy_purge.last_run_at)
              : 'Never'}
          </span>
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
