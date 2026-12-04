import type { ReactNode } from 'react';
import { ApiError } from '../api/client';
import { useHealth, type Health } from '../api/health';

type Tone = 'ok' | 'warn' | 'danger' | 'muted';

const dotClass: Record<Tone, string> = {
  ok: 'bg-ok',
  warn: 'bg-warn',
  danger: 'bg-danger',
  muted: 'bg-ink-muted',
};

function StatusRow({ label, tone, children }: { label: string; tone: Tone; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 border-t border-line py-3 sm:flex-row sm:items-baseline sm:gap-4">
      <dt className="text-sm text-ink-muted sm:w-40 sm:shrink-0">{label}</dt>
      <dd className="flex items-baseline gap-2 text-ink">
        <span
          aria-hidden="true"
          className={`inline-block size-2.5 shrink-0 translate-y-px rounded-full ${dotClass[tone]}`}
        />
        <span>{children}</span>
      </dd>
    </div>
  );
}

function databaseRow(database: Health['database']) {
  if (database.ok) {
    const latency = database.latency_ms === null ? '' : ` (${database.latency_ms} ms)`;
    return { tone: 'ok' as const, text: `Connected${latency}` };
  }
  return { tone: 'danger' as const, text: 'Unavailable' };
}

function llmRow(llm: Health['llm']) {
  if (llm.configured) {
    const model = llm.model ? ` · ${llm.model}` : '';
    return { tone: 'ok' as const, text: `${llm.provider}${model}` };
  }
  return { tone: 'warn' as const, text: `Not configured (fallback ${llm.fallback_model})` };
}

function HealthDetails({ health }: { health: Health }) {
  const healthy = health.status === 'ok';
  const database = databaseRow(health.database);
  const llm = llmRow(health.llm);

  return (
    <>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <span
          aria-hidden="true"
          className={`inline-block size-3 rounded-full ${healthy ? 'bg-ok' : 'bg-warn'}`}
        />
        {healthy ? 'API healthy' : 'API degraded'}
      </h2>
      <dl className="mt-4">
        <StatusRow label="Database" tone={database.tone}>
          {database.text}
        </StatusRow>
        <StatusRow label="Language model" tone={llm.tone}>
          {llm.text}
        </StatusRow>
        <StatusRow label="SMS gateway" tone={health.sms_gateway.configured ? 'ok' : 'warn'}>
          {health.sms_gateway.configured ? 'Configured' : 'Not configured'}
        </StatusRow>
        <StatusRow label="Version" tone="muted">
          {health.version} ({health.environment})
        </StatusRow>
      </dl>
    </>
  );
}

export function SystemStatus() {
  const { data, error, isPending, isError, isFetching, refetch } = useHealth();

  let content: ReactNode;
  if (isPending) {
    content = (
      <p role="status" className="text-ink-muted">
        Checking system status…
      </p>
    );
  } else if (isError) {
    const message =
      error instanceof ApiError ? error.message : 'Something went wrong while checking status.';
    content = (
      <div role="alert">
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          <span aria-hidden="true" className="inline-block size-3 rounded-full bg-danger" />
          API unreachable
        </h2>
        <p className="mt-2 text-ink-muted">{message}</p>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="mt-4 rounded-md bg-accent-600 px-4 py-2 font-medium text-white hover:bg-accent-700 disabled:opacity-60"
        >
          {isFetching ? 'Trying again…' : 'Try again'}
        </button>
      </div>
    );
  } else {
    content = <HealthDetails health={data} />;
  }

  return (
    <section
      aria-label="System status"
      className="rounded-lg border border-line bg-surface p-5 shadow-sm sm:p-6"
    >
      {content}
    </section>
  );
}
