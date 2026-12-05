import { useState } from 'react';
import { useParams } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatusChip,
  TextArea,
  TextField,
  UrduText,
  hasUrdu,
} from '../../components/ui';
import { useCaseVerifications } from '../approvals/api';
import { useCase, useCloseCase, useRevealPhone, useSendMessage, useUpdateCase } from './api';
import { getToken } from '../../auth/token-store';
import { AgentActivity } from './AgentActivity';
import { MatchCandidates } from './MatchCandidates';
import { CaseStatusChip } from './status';
import { useEventStream } from './useEventStream';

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
  const live = useEventStream(id);
  if (query.isLoading) return <Skeleton label="Loading case" lines={8} />;
  if (query.isError || !query.data)
    return <ErrorState message="Could not load this case." onRetry={() => void query.refetch()} />;
  const item = query.data;
  return (
    <div className="space-y-5">
      <PageHeader
        title={item.case_no}
        description={`${item.source.toUpperCase()} report · ${live === 'live' ? 'Live' : 'Reconnecting…'}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {canLead && (
              <Button
                variant="secondary"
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
      <div className="grid gap-5 lg:grid-cols-2 xl:grid-cols-3">
        <div className="space-y-4">
          <Card
            title="Report"
            actions={
              <Button
                variant="secondary"
                onClick={() => {
                  setName(item.name ?? '');
                  setEditing(!editing);
                }}
              >
                Edit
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
              <dl className="grid grid-cols-2 gap-3">
                <dt className="text-ink-muted">Name</dt>
                <dd>{item.name || 'Unknown'}</dd>
                <dt className="text-ink-muted">Age / sex</dt>
                <dd>
                  {item.age_years ?? 'Unknown'} · {item.sex}
                </dd>
                <dt className="text-ink-muted">Origin</dt>
                <dd>
                  {item.origin_village || '—'}, {item.origin_district || '—'}
                </dd>
                <dt className="text-ink-muted">Last seen</dt>
                <dd>{item.last_seen_place || '—'}</dd>
                <dt className="text-ink-muted">Clothing</dt>
                <dd>{item.clothing || '—'}</dd>
                <dt className="text-ink-muted">Marks</dt>
                <dd>{item.marks || '—'}</dd>
              </dl>
            )}
          </Card>
          <Card title="Reporter">
            <p>{reveal.data?.phone ?? item.phone_masked}</p>
            {canLead && (
              <Button
                variant="secondary"
                onClick={() => {
                  setRevealOpen(true);
                }}
              >
                Reveal number
              </Button>
            )}
            {item.opted_out && (
              <p role="status" className="mt-3 rounded bg-amber-50 p-3 text-warn">
                This contact opted out. No further SMS can be sent.
              </p>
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
        <Card title="SMS thread">
          <ol className="space-y-3" aria-live="polite">
            {item.messages.map((message) => (
              <li
                key={message.id}
                className={`max-w-[85%] rounded p-3 ${message.direction === 'out' ? 'ml-auto bg-accent-50' : 'bg-paper'}`}
              >
                <span className="sr-only">
                  {message.direction === 'out' ? 'Milaap' : 'Reporter'}:
                </span>
                {hasUrdu(message.body) ? (
                  <UrduText>{message.body}</UrduText>
                ) : (
                  <p>{message.body}</p>
                )}
                <small className="text-ink-muted">
                  {message.direction === 'out' ? message.status : 'received'} ·{' '}
                  {new Date(message.created_at).toLocaleString()}
                </small>
              </li>
            ))}
          </ol>
          {canLead && (
            <form
              className="mt-4 space-y-2"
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
                onChange={(event) => {
                  setText(event.target.value);
                }}
              />
              <p className="text-sm text-ink-muted">
                {text.length}/480 characters · {segments(text)} segment
                {segments(text) === 1 ? '' : 's'}
              </p>
              <Button
                type="submit"
                loading={send.isPending}
                disabled={!text.trim() || item.opted_out}
              >
                Send SMS
              </Button>
            </form>
          )}
        </Card>
        <div className="space-y-4 lg:col-span-2 xl:col-span-1">
          <AgentActivity caseId={id} />
          <MatchCandidates caseId={id} />
          <Card title="Verification">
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
                  <li key={v.id} className="space-y-1 rounded border border-line p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{v.topic}</span>
                      <StatusChip
                        tone={
                          v.result === 'match'
                            ? 'ok'
                            : v.result === 'partial'
                              ? 'warn'
                              : v.result === 'pending'
                                ? 'info'
                                : 'danger'
                        }
                      >
                        {v.result.replace('_', ' ')}
                      </StatusChip>
                    </div>
                    <p className="text-ink-muted">{v.question_text}</p>
                    {v.reply_text && <p>Reply: {v.reply_text}</p>}
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>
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
