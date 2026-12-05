import {
  Bot,
  Check,
  CheckCheck,
  Download,
  Edit3,
  FileText,
  Lock,
  MessageSquare,
  Phone,
  Send,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import { useState } from 'react';
import { useParams } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import { getToken } from '../../auth/token-store';
import {
  Badge,
  Button,
  Callout,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatusChip,
  Stepper,
  Tabs,
  TextArea,
  TextField,
  UrduText,
  hasUrdu,
  type StepItem,
} from '../../components/ui';
import { formatKarachiTime, formatRelativeTime } from '../../lib/datetime';
import { useCaseVerifications } from '../approvals/api';
import { AgentActivity } from './AgentActivity';
import { useCase, useCloseCase, useRevealPhone, useSendMessage, useUpdateCase } from './api';
import { MatchCandidates } from './MatchCandidates';
import { CaseStatusChip } from './status';
import type { CaseStatus } from './types';
import { useEventStream } from './useEventStream';

const LIFECYCLE_STEPS: readonly StepItem[] = [
  { key: 'reported', label: 'Reported' },
  { key: 'details', label: 'Details complete' },
  { key: 'searching', label: 'Searching' },
  { key: 'candidate', label: 'Possible match' },
  { key: 'verifying', label: 'Verifying' },
  { key: 'approval', label: 'Awaiting approval' },
  { key: 'scheduled', label: 'Reunion scheduled' },
  { key: 'reunited', label: 'Reunited' },
];

const STATUS_STEP_INDEX: Record<CaseStatus, number> = {
  received: 0,
  needs_info: 0,
  searching: 2,
  no_match_watching: 2,
  candidate_found: 3,
  verifying: 4,
  awaiting_approval: 5,
  reunification_sent: 6,
  reunited: 7,
  escalated: 5,
  closed: 7,
};

const PURPOSE_LABELS: Record<string, string> = {
  ack: 'Acknowledgement',
  intake_followup: 'Follow-up',
  verification: 'Verification',
  reunification: 'Reunification',
  manual: 'Coordinator SMS',
  confirm: 'Confirmation',
};

function segments(text: string) {
  return text.length <= 160 ? 1 : Math.ceil(text.length / 153);
}

export function CasePage() {
  const { id = '' } = useParams();
  const { user } = useAuth();
  const canLead = user?.role !== 'volunteer';
  const query = useCase(id);
  const close = useCloseCase(id);
  const reveal = useRevealPhone(id);
  const send = useSendMessage(id);
  const update = useUpdateCase(id);
  const verifications = useCaseVerifications(id);
  const [text, setText] = useState('');
  const [reason, setReason] = useState('');
  const [closeOpen, setCloseOpen] = useState(false);
  const [revealOpen, setRevealOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState('');
  const [mobileTab, setMobileTab] = useState<'report' | 'messages' | 'agent'>('report');
  const live = useEventStream(id);

  if (query.isLoading) return <Skeleton label="Loading case" lines={8} />;
  if (query.isError || !query.data)
    return <ErrorState message="Could not load this case." onRetry={() => void query.refetch()} />;
  const item = query.data;

  const reportPane = (
    <div className="space-y-4">
      <Card
        title="Report"
        subtitle={
          <span className="inline-flex items-center gap-1.5">
            {item.source === 'sms' ? (
              <Badge tone="agent" icon={<Bot className="size-3" />}>
                Intake Agent · SMS
              </Badge>
            ) : (
              <Badge tone="human" icon={<UserCheck className="size-3" />}>
                Desk staff
              </Badge>
            )}
          </span>
        }
        actions={
          <Button
            variant="secondary"
            size="sm"
            icon={<Edit3 className="size-3.5" />}
            onClick={() => {
              setName(item.name ?? '');
              setEditing(!editing);
            }}
          >
            {editing ? 'Cancel' : 'Edit'}
          </Button>
        }
      >
        {editing ? (
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              void update.mutateAsync({ name }).then(() => {
                setEditing(false);
              });
            }}
          >
            <TextField
              label="Name"
              value={name}
              onChange={(event) => {
                setName(event.target.value);
              }}
            />
            <Button type="submit" loading={update.isPending}>
              Save
            </Button>
          </form>
        ) : (
          <div className="space-y-4 text-sm">
            <div>
              <h3 className="mb-2 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                Person details
              </h3>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-ink-muted">Name</dt>
                <dd className="font-medium text-ink">
                  {item.name ? (
                    hasUrdu(item.name) ? (
                      <UrduText>{item.name}</UrduText>
                    ) : (
                      item.name
                    )
                  ) : (
                    'Unknown'
                  )}
                </dd>
                <dt className="text-ink-muted">Age / sex</dt>
                <dd className="tabular-nums">
                  {item.age_years ?? 'Unknown'} · {item.sex}
                </dd>
              </dl>
            </div>

            <div>
              <h3 className="mb-2 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                Origin &amp; last seen
              </h3>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-ink-muted">Origin</dt>
                <dd>
                  {item.origin_village || '—'}, {item.origin_district || '—'}
                </dd>
                <dt className="text-ink-muted">Last seen</dt>
                <dd>{item.last_seen_place || '—'}</dd>
              </dl>
            </div>

            <div>
              <h3 className="mb-2 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                Appearance
              </h3>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-ink-muted">Clothing</dt>
                <dd>{item.clothing || '—'}</dd>
                <dt className="text-ink-muted">Marks</dt>
                <dd>{item.marks || '—'}</dd>
              </dl>
            </div>
          </div>
        )}
      </Card>

      <Card
        title="Reporter"
        subtitle="Encrypted contact record"
        actions={<Lock aria-hidden="true" className="size-4 text-accent-700" />}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="inline-flex items-center gap-2 font-mono text-sm font-semibold text-ink tabular-nums">
              <Phone aria-hidden="true" className="size-4 text-ink-muted" />
              {reveal.data?.phone ?? item.phone_masked}
            </p>
            <p className="mt-1 text-xs text-ink-muted">
              Phone numbers stay masked; revealing one writes to the audit log.
            </p>
          </div>
          {canLead && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setRevealOpen(true);
              }}
            >
              Reveal number
            </Button>
          )}
        </div>
        {item.opted_out && (
          <Callout tone="warn" role="status" className="mt-3">
            This contact opted out. No further SMS can be sent.
          </Callout>
        )}
      </Card>

      {canLead && item.status !== 'closed' && (
        <Button
          variant="danger"
          onClick={() => {
            setCloseOpen(true);
          }}
        >
          Close case
        </Button>
      )}
    </div>
  );

  const messagesPane = (
    <Card
      title="SMS thread"
      subtitle={`${item.messages.length} message${item.messages.length === 1 ? '' : 's'} · Family SMS stays in original script`}
    >
      <ol className="space-y-3" aria-live="polite">
        {item.messages.map((message) => {
          const isOut = message.direction === 'out';
          const purposeLabel = PURPOSE_LABELS[message.purpose] ?? message.purpose;
          return (
            <li
              key={message.id}
              className={`max-w-[88%] rounded-2xl border p-3.5 ${
                isOut
                  ? 'ml-auto border-accent-100 bg-accent-50'
                  : 'border-line bg-stone/45'
              }`}
            >
              <div className="mb-1.5 flex items-center justify-between gap-2 text-[11px] text-ink-muted">
                <span className="font-semibold text-ink">
                  {isOut ? 'Milaap' : 'Reporter'}
                </span>
                <span className="rounded bg-surface/80 px-1.5 py-0.5 font-medium">
                  {purposeLabel}
                </span>
              </div>
              <span className="sr-only">{isOut ? 'Milaap' : 'Reporter'}:</span>
              {hasUrdu(message.body) ? (
                <UrduText className="text-base">{message.body}</UrduText>
              ) : (
                <p className="text-sm leading-relaxed text-ink">{message.body}</p>
              )}
              <div
                className="mt-2 flex items-center justify-end gap-1.5 text-[11px] text-ink-muted tabular-nums"
                title={formatKarachiTime(message.created_at)}
              >
                <span>{formatRelativeTime(message.created_at)}</span>
                {isOut && (
                  <>
                    <span aria-hidden="true">·</span>
                    <span className="inline-flex items-center gap-0.5">
                      {message.status === 'delivered' ? (
                        <CheckCheck aria-hidden="true" className="size-3 text-ok" />
                      ) : (
                        <Check aria-hidden="true" className="size-3" />
                      )}
                      {message.status}
                    </span>
                  </>
                )}
                {!isOut && <span>· received</span>}
              </div>
            </li>
          );
        })}
      </ol>
      {canLead && (
        <form
          className="mt-5 space-y-2.5 border-t border-line pt-4"
          onSubmit={(event) => {
            event.preventDefault();
            void send.mutateAsync(text).then(() => {
              setText('');
            });
          }}
        >
          <TextArea
            label="Message reporter"
            value={text}
            maxLength={480}
            disabled={item.opted_out}
            placeholder="Write a plain, respectful SMS update…"
            onChange={(event) => {
              setText(event.target.value);
            }}
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-ink-muted tabular-nums">
              {text.length}/480 characters · {segments(text)} segment
              {segments(text) === 1 ? '' : 's'}
            </p>
            <Button
              type="submit"
              icon={<Send className="size-4" />}
              loading={send.isPending}
              disabled={!text.trim() || item.opted_out}
            >
              Send SMS
            </Button>
          </div>
        </form>
      )}
    </Card>
  );

  const agentPane = (
    <div className="space-y-4 lg:col-span-2 xl:col-span-1">
      <AgentActivity caseId={id} />
      <MatchCandidates caseId={id} />
      <Card
        title={
          <span className="inline-flex items-center gap-2">
            <ShieldCheck aria-hidden="true" className="size-4 text-accent-700" />
            Verification
          </span>
        }
      >
        {verifications.isLoading ? (
          <Skeleton label="Loading verification timeline" lines={3} />
        ) : verifications.isError ? (
          <ErrorState
            message="Could not load verification timeline."
            onRetry={() => void verifications.refetch()}
          />
        ) : !(verifications.data ?? []).length ? (
          <EmptyState
            title="No verification yet"
            description="Private-fact verification starts automatically when a match is found."
          />
        ) : (
          <ol className="space-y-2.5 text-sm">
            {(verifications.data ?? []).map((v) => (
              <li key={v.id} className="space-y-1.5 rounded-xl border border-line bg-paper/50 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">{v.topic}</span>
                  <StatusChip status={v.result} />
                </div>
                <p className="text-ink-muted">{v.question_text}</p>
                {v.reply_text && (
                  <p className="rounded-lg bg-surface px-2.5 py-1.5 text-ink">
                    <span className="text-xs font-medium text-ink-muted">Reply: </span>
                    {v.reply_text}
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  );

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow={
          <>
            <Badge tone="neutral">{item.source.toUpperCase()} report</Badge>
            <span className="tabular-nums" title={formatKarachiTime(item.updated_at)}>
              Updated {formatRelativeTime(item.updated_at)}
            </span>
          </>
        }
        title={<span className="tabular-nums">{item.case_no}</span>}
        description={
          <span className="inline-flex flex-wrap items-center gap-2">
            <span>{item.name || 'Person details pending'}</span>
            <span aria-hidden="true">·</span>
            <span>{live === 'live' ? 'Live updates active' : 'Reconnecting…'}</span>
          </span>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {canLead && (
              <Button
                variant="secondary"
                size="sm"
                icon={<Download className="size-3.5" />}
                onClick={() => {
                  const base = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';
                  const token = getToken();
                  void fetch(`${base}/cases/${id}/run-log.md`, {
                    headers: token ? { Authorization: `Bearer ${token}` } : {},
                  })
                    .then((res) => res.blob())
                    .then((blob) => {
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement('a');
                      a.href = url;
                      a.download = `run-log-${item.case_no}.md`;
                      a.click();
                      URL.revokeObjectURL(url);
                    });
                }}
              >
                Download run log
              </Button>
            )}
            <CaseStatusChip status={item.status} />
          </div>
        }
      />

      <Stepper
        steps={LIFECYCLE_STEPS}
        currentIndex={STATUS_STEP_INDEX[item.status]}
        escalated={item.status === 'escalated'}
        closed={item.status === 'closed'}
      />

      {/* Mobile Tabs */}
      <div className="lg:hidden">
        <Tabs
          label="Case sections"
          value={mobileTab}
          onChange={setMobileTab}
          options={[
            { value: 'report', label: 'Report', icon: <FileText className="size-4" /> },
            {
              value: 'messages',
              label: 'SMS thread',
              icon: <MessageSquare className="size-4" />,
              badge: item.messages.length,
            },
            { value: 'agent', label: 'Agent & matches', icon: <Bot className="size-4" /> },
          ]}
        />
        <div className="mt-4">
          {mobileTab === 'report' ? reportPane : mobileTab === 'messages' ? messagesPane : agentPane}
        </div>
      </div>

      {/* Desktop Multi-Column Workspace */}
      <div className="hidden gap-5 lg:grid lg:grid-cols-2 xl:grid-cols-3">
        {reportPane}
        {messagesPane}
        {agentPane}
      </div>

      <ConfirmDialog
        open={revealOpen}
        title="Reveal phone number?"
        description="This privacy-sensitive action is recorded in the audit log."
        confirmLabel="Reveal"
        onConfirm={() => {
          void reveal.mutateAsync().then(() => {
            setRevealOpen(false);
          });
        }}
        onCancel={() => {
          setRevealOpen(false);
        }}
      />
      <ConfirmDialog
        open={closeOpen}
        title="Close this case?"
        description="A reason is required and the reporter will be notified."
        confirmLabel="Close case"
        tone="danger"
        busy={close.isPending}
        error={!reason.trim() ? 'Enter a reason.' : undefined}
        onConfirm={() => {
          if (reason.trim())
            void close.mutateAsync(reason).then(() => {
              setCloseOpen(false);
            });
        }}
        onCancel={() => {
          setCloseOpen(false);
        }}
      >
        <TextArea
          label="Reason"
          value={reason}
          onChange={(event) => {
            setReason(event.target.value);
          }}
        />
      </ConfirmDialog>
    </div>
  );
}
