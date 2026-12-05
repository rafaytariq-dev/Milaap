import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Cpu,
  ListChecks,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { useState } from 'react';
import { useAuth } from '../../auth/auth-context';
import {
  Badge,
  Button,
  Callout,
  Card,
  EmptyState,
  ErrorState,
  Skeleton,
  StatusChip,
} from '../../components/ui';
import { useCaseRuns, useRerunIntake, useRerunMatch, useRunDetail } from './api';
import type { AgentRun, AgentStep } from './types';

const FIELD_LABELS: Record<string, string> = {
  name: 'Name',
  age_years: 'Age (years)',
  sex: 'Sex',
  origin_village: 'Home village',
  origin_district: 'Home district',
  last_seen_place: 'Last seen place',
  last_seen_at: 'Last seen time',
  clothing: 'Clothing',
  marks: 'Distinguishing marks',
  confidence: 'Confidence',
  evidence: 'Evidence',
  question_key: 'Question topic',
  text: 'SMS text',
  summary: 'Summary',
  reason: 'Reason',
  outcome: 'Outcome',
  note: 'Note',
  updated_fields: 'Updated fields',
  skipped_staff_edited: 'Skipped (staff edited)',
  followups_asked: 'Follow-ups sent',
  status: 'Case status',
};

const TOOL_LABELS: Record<string, string> = {
  record_plan: 'Recorded plan',
  update_report: 'Updated report details',
  ask_followup: 'Sent follow-up SMS',
  mark_ready_for_search: 'Marked ready for search',
  choose_fact: 'Selected private fact topic',
  send_verification_question: 'Sent verification SMS',
  extract_claim: 'Extracted family claim',
  submit_for_grading: 'Graded claim',
  propose_match: 'Proposed match for approval',
  reject_candidate: 'Rejected possible match',
  escalate: 'Escalated to coordinator',
  finish: 'Finished run',
};

function formatDuration(startedAt: string, finishedAt: string | null): string {
  if (!finishedAt) return 'In progress';
  const ms = Math.max(0, new Date(finishedAt).getTime() - new Date(startedAt).getTime());
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

function asText(value: unknown, fallback = ''): string {
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return fallback;
}

function formatValue(value: unknown): string {
  if (Array.isArray(value)) return value.map((item) => asText(item, '')).join(', ');
  if (typeof value === 'object' && value !== null) {
    return Object.entries(value)
      .map(([k, v]) => `${FIELD_LABELS[k] ?? k}: ${asText(v, '')}`)
      .join('; ');
  }
  return asText(value, '');
}

function StepIcon({ kind }: { kind: AgentStep['kind'] }) {
  switch (kind) {
    case 'plan':
      return <ListChecks aria-hidden="true" className="size-3.5 text-agent" />;
    case 'guard':
      return <ShieldAlert aria-hidden="true" className="size-3.5 text-warn" />;
    case 'fallback':
      return <Cpu aria-hidden="true" className="size-3.5 text-warn" />;
    case 'error':
      return <AlertTriangle aria-hidden="true" className="size-3.5 text-danger" />;
    case 'tool_result':
      return <CheckCircle2 aria-hidden="true" className="size-3.5 text-ok" />;
    case 'model_output':
      return <Sparkles aria-hidden="true" className="size-3.5 text-agent" />;
    default:
      return <Wrench aria-hidden="true" className="size-3.5 text-accent-700" />;
  }
}

function StepDetails({ step }: { step: AgentStep }) {
  const payload = step.payload;

  if (step.kind === 'plan' && Array.isArray(payload.steps)) {
    return (
      <ol className="mt-2 space-y-1.5 text-sm">
        {(payload.steps as unknown[]).map((item, idx) => (
          <li key={idx} className="flex items-start gap-2">
            <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-agent-soft text-[11px] font-bold text-agent tabular-nums">
              {idx + 1}
            </span>
            <span>{asText(item, '')}</span>
          </li>
        ))}
      </ol>
    );
  }

  if (step.kind === 'guard') {
    return (
      <p className="mt-1.5 text-sm font-medium text-warn">
        Blocked: {asText(payload.reason, 'Refused by safety rule')}
      </p>
    );
  }

  if (step.kind === 'fallback') {
    const updated = Array.isArray(payload.updated_fields)
      ? (payload.updated_fields as unknown[]).map((f) => FIELD_LABELS[asText(f)] ?? asText(f))
      : [];
    return (
      <div className="mt-1 text-sm">
        {step.name === 'fallback_extract' && (
          <p>
            Deterministic extractor:{' '}
            {updated.length ? `extracted ${updated.join(', ')}` : 'no new fields found'}.
          </p>
        )}
        {step.name === 'fallback_followup' && (
          <p>Sent generic follow-up for {asText(payload.question_key, 'missing details')}.</p>
        )}
        {step.name === 'fallback_ready' && <p>Minimum fields met; queued matching.</p>}
        {step.name === 'fallback_escalate' && (
          <p>Missing required fields; escalated to coordinator.</p>
        )}
      </div>
    );
  }

  if (step.kind === 'model_output') {
    const tools = Array.isArray(payload.tool_names) ? (payload.tool_names as string[]) : [];
    return (
      <p className="mt-1 text-sm text-ink-muted">
        {tools.length
          ? `Chose: ${tools.map((t) => TOOL_LABELS[t] ?? t).join(', ')}`
          : asText(payload.text, 'Model response')}
      </p>
    );
  }

  if (step.kind === 'tool_call') {
    const entries = Object.entries(payload).filter(
      ([, v]) => v !== null && v !== undefined && v !== '',
    );
    if (!entries.length) return null;
    return (
      <dl className="mt-1.5 space-y-1 text-sm">
        {entries.map(([key, value]) => (
          <div key={key} className="flex flex-wrap gap-x-2">
            <dt className="font-medium text-ink-muted">{FIELD_LABELS[key] ?? key}:</dt>
            <dd className="break-words text-ink">{formatValue(value)}</dd>
          </div>
        ))}
      </dl>
    );
  }

  if (step.kind === 'tool_result') {
    const ok = payload.ok !== false;
    return (
      <p className="mt-1 text-sm text-ink-muted">
        {ok ? 'Completed' : `Refused: ${asText(payload.error, 'error')}`}
        {Array.isArray(payload.updated_fields) && payload.updated_fields.length > 0 && (
          <> ({(payload.updated_fields as string[]).map((f) => FIELD_LABELS[f] ?? f).join(', ')})</>
        )}
      </p>
    );
  }

  if (step.kind === 'error') {
    return (
      <p className="mt-1 text-sm text-danger">
        {asText(payload.error, asText(payload.reason, 'Error'))}
      </p>
    );
  }

  return null;
}

function RunTimeline({ run }: { run: AgentRun }) {
  const detail = useRunDetail(run.id);
  if (detail.isLoading) return <Skeleton label="Loading agent steps" lines={4} />;
  if (detail.isError || !detail.data) {
    return (
      <ErrorState message="Could not load agent steps." onRetry={() => void detail.refetch()} />
    );
  }
  const steps = detail.data.steps;
  if (!steps.length) {
    return <p className="text-sm text-ink-muted">Waiting for first step…</p>;
  }
  return (
    <ol className="space-y-2.5 border-l-2 border-agent/25 pl-4" aria-live="polite">
      {steps.map((step) => {
        const isGuard = step.kind === 'guard';
        const isFallback = step.kind === 'fallback';
        const isError = step.kind === 'error';
        const boxClass = isGuard
          ? 'border-warn/40 bg-warn-soft'
          : isFallback
            ? 'border-warn/30 bg-warn-soft/60'
            : isError
              ? 'border-danger/35 bg-danger-soft'
              : 'border-line bg-surface';
        return (
          <li key={step.id} className={`rounded-xl border p-3 ${boxClass}`}>
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-ink">
                <StepIcon kind={step.kind} />
                <span>
                  {step.seq}.{' '}
                  {isGuard
                    ? 'Blocked by safety rule'
                    : (TOOL_LABELS[step.name] ?? step.name.replaceAll('_', ' '))}
                </span>
              </span>
              <span className="text-ink-muted tabular-nums">
                {step.kind.replaceAll('_', ' ')}
                {step.duration_ms !== null ? ` · ${step.duration_ms} ms` : ''}
              </span>
            </div>
            <StepDetails step={step} />
          </li>
        );
      })}
    </ol>
  );
}

export function AgentActivity({ caseId }: { caseId: string }) {
  const { user } = useAuth();
  const canLead = user?.role === 'admin' || user?.role === 'coordinator';
  const runsQuery = useCaseRuns(caseId);
  const rerunIntake = useRerunIntake(caseId);
  const rerunMatch = useRerunMatch(caseId);
  const [expandedRunId, setExpandedRunId] = useState<string | null>(null);

  const actions = canLead ? (
    <div className="flex flex-wrap gap-2">
      <Button
        variant="secondary"
        size="sm"
        icon={<RefreshCw className="size-3.5" />}
        loading={rerunIntake.isPending}
        onClick={() => void rerunIntake.mutateAsync()}
      >
        Re-run intake
      </Button>
      <Button
        variant="secondary"
        size="sm"
        icon={<RefreshCw className="size-3.5" />}
        loading={rerunMatch.isPending}
        onClick={() => void rerunMatch.mutateAsync()}
      >
        Re-run matching
      </Button>
    </div>
  ) : undefined;

  if (runsQuery.isLoading) {
    return (
      <Card title="Agent activity" actions={actions}>
        <Skeleton label="Loading agent activity" lines={4} />
      </Card>
    );
  }

  if (runsQuery.isError) {
    return (
      <Card title="Agent activity" actions={actions}>
        <ErrorState
          message="Could not load agent activity."
          onRetry={() => void runsQuery.refetch()}
        />
      </Card>
    );
  }

  const runs = runsQuery.data ?? [];
  const isScripted = runs.some((r) => r.provider === 'scripted');
  const latest = runs[0];
  if (!latest) {
    return (
      <Card title="Agent activity" actions={actions}>
        <EmptyState
          icon={<Bot className="size-5 text-agent" />}
          title="The agent has not run on this case yet"
          description="Inbound SMS messages automatically start the Intake Agent."
        />
      </Card>
    );
  }

  const earlier = runs.slice(1);

  return (
    <Card
      title={
        <span className="inline-flex items-center gap-2">
          <span>Agent activity</span>
          <Badge tone="agent" icon={<Bot className="size-3" />}>
            AI trace
          </Badge>
        </span>
      }
      actions={actions}
    >
      {isScripted && (
        <Callout tone="warn" role="status" className="mb-4">
          Scripted demo model — not live AI
        </Callout>
      )}
      <div className="space-y-4">
        <div className="space-y-3 rounded-xl border border-agent/20 bg-agent-soft/40 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-ink capitalize">{latest.agent} agent</span>
              <StatusChip status={latest.status} />
              {latest.status === 'fallback' && (
                <StatusChip tone="warn">Fallback mode: model unavailable</StatusChip>
              )}
            </div>
            <span className="text-xs font-medium text-ink-muted tabular-nums">
              {formatDuration(latest.started_at, latest.finished_at)}
            </span>
          </div>
          <p className="text-xs text-ink-muted tabular-nums">
            {latest.provider && latest.model
              ? `${latest.provider} · ${latest.model}`
              : 'Deterministic fallback'}{' '}
            · {latest.step_count} steps
          </p>
          <RunTimeline run={latest} />
        </div>

        {earlier.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
              Earlier runs ({earlier.length})
            </h3>
            <ul className="space-y-2">
              {earlier.map((run) => {
                const isOpen = expandedRunId === run.id;
                return (
                  <li key={run.id} className="rounded-xl border border-line bg-paper/50 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2 text-sm">
                        <span className="font-medium capitalize">{run.agent}</span>
                        <StatusChip status={run.status} />
                        {run.status === 'fallback' && (
                          <StatusChip tone="warn">Fallback mode: model unavailable</StatusChip>
                        )}
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        icon={
                          isOpen ? (
                            <ChevronDown className="size-3.5" />
                          ) : (
                            <ChevronRight className="size-3.5" />
                          )
                        }
                        onClick={() => {
                          setExpandedRunId(isOpen ? null : run.id);
                        }}
                      >
                        {isOpen ? 'Hide steps' : `Show steps (${run.step_count})`}
                      </Button>
                    </div>
                    {isOpen && (
                      <div className="mt-3">
                        <RunTimeline run={run} />
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </div>
    </Card>
  );
}
