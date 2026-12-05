import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router';
import { ApiError } from '../../api/client';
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
  type StatusTone,
} from '../../components/ui';
import { useDecideMatch, useMatchCard } from './api';
import type { ApprovalDecision, VerificationResult } from './types';

const gradeTone: Record<VerificationResult, StatusTone> = {
  match: 'ok',
  partial: 'warn',
  no_match: 'danger',
  expired: 'danger',
  pending: 'info',
};

const FACTOR_LABELS: Record<string, string> = {
  name: 'Name',
  age: 'Age',
  sex: 'Sex',
  origin: 'Origin',
  appearance: 'Appearance',
};

const ERROR_MESSAGES: Record<string, string> = {
  second_approval_required_by_other:
    'You already recorded the first approval. A different coordinator must provide the second approval for a child under 5.',
  no_facts_left:
    'No unused private facts remain for this person. Approve, reject, or add a new private fact on the found person page first.',
  not_awaiting_approval: 'This match is no longer awaiting approval.',
  person_already_reunifying:
    'Another reunification is already scheduled or completed for this found person.',
};

function defaultMeetAtLocal(): string {
  const now = new Date();
  now.setMinutes(0, 0, 0);
  now.setHours(now.getHours() + 2);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:00`;
}

function formatSmsPreview(campName: string, meetAtLocal: string): string {
  const parsed = meetAtLocal ? new Date(meetAtLocal) : null;
  const when =
    parsed && !Number.isNaN(parsed.getTime())
      ? parsed.toLocaleString(undefined, {
          day: '2-digit',
          month: 'short',
          hour: '2-digit',
          minute: '2-digit',
        })
      : '—';
  return `Milaap: Ummeed ki khabar. ${campName} ke Milaap desk par ${when} aayen. Pickup code: ••••••. Apna CNIC ya koi shanakht saath laayen.`;
}

function readableError(err: unknown): string {
  if (err instanceof ApiError) {
    return ERROR_MESSAGES[err.code] ?? err.message;
  }
  return 'Could not save decision. Please try again.';
}

export function MatchCardPage() {
  const { id = '' } = useParams();
  const query = useMatchCard(id);
  const decide = useDecideMatch(id);

  const [meetAt, setMeetAt] = useState(defaultMeetAtLocal);
  const [approveNote, setApproveNote] = useState('');
  const [actionNote, setActionNote] = useState('');
  const [pendingAction, setPendingAction] = useState<ApprovalDecision | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  const smsPreview = useMemo(
    () => (query.data ? formatSmsPreview(query.data.found_person.camp_name, meetAt) : ''),
    [query.data, meetAt],
  );

  if (query.isLoading) return <Skeleton label="Loading match card" lines={8} />;
  if (query.isError || !query.data) {
    return <ErrorState message="Could not load match card." onRetry={() => void query.refetch()} />;
  }

  const card = query.data;
  const pct = Math.round(card.score * 100);
  const awaitingDecision = card.status === 'verified';

  async function confirmDecision() {
    if (!pendingAction) return;
    setActionError(null);
    setActionMessage(null);
    try {
      const body =
        pendingAction === 'approved'
          ? {
              decision: 'approved' as const,
              meet_at: new Date(meetAt).toISOString(),
              note: approveNote.trim() || undefined,
            }
          : {
              decision: pendingAction,
              note: actionNote.trim(),
            };
      const res = await decide.mutateAsync(body);
      setPendingAction(null);
      if (res.awaiting_second_approval) {
        setActionMessage(
          'First approval recorded. A second, different coordinator must approve before the SMS is sent.',
        );
      } else if (pendingAction === 'approved') {
        setActionMessage('Reunification approved and SMS queued for the family.');
      } else if (pendingAction === 'rejected') {
        setActionMessage('Candidate rejected and neutral update queued.');
      } else {
        setActionMessage('Requested another verification question.');
      }
    } catch (err) {
      setPendingAction(null);
      setActionError(readableError(err));
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Match card · ${card.case.case_no} ↔ ${card.found_person.ref_no}`}
        description={`Score ${pct}% · Case ${card.case.status.replaceAll('_', ' ')}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip tone={card.status === 'approved' ? 'ok' : 'info'}>
              {card.status.replaceAll('_', ' ')}
            </StatusChip>
            {card.needs_second_approval && (
              <StatusChip tone="warn">Under 5 · 2 coordinators required</StatusChip>
            )}
          </div>
        }
      />

      {actionMessage && (
        <p
          role="status"
          className="rounded border border-accent-700 bg-accent-50 p-3 text-accent-700"
        >
          {actionMessage}
        </p>
      )}
      {actionError && (
        <p role="alert" className="rounded border border-danger bg-red-50 p-3 text-danger">
          {actionError}
        </p>
      )}

      <div className="grid gap-5 md:grid-cols-2">
        <Card title="What the family said">
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <dt className="text-ink-muted">Name</dt>
            <dd>{card.case.name || 'Unknown'}</dd>
            <dt className="text-ink-muted">Age / sex</dt>
            <dd>
              {card.case.age_years ?? 'Unknown'} · {card.case.sex}
            </dd>
            <dt className="text-ink-muted">Origin</dt>
            <dd>
              {card.case.origin_village || '—'}, {card.case.origin_district || '—'}
            </dd>
            <dt className="text-ink-muted">Last seen</dt>
            <dd>{card.case.last_seen_place || '—'}</dd>
            <dt className="text-ink-muted">Clothing</dt>
            <dd>{card.case.clothing || '—'}</dd>
            <dt className="text-ink-muted">Marks</dt>
            <dd>{card.case.marks || '—'}</dd>
            <dt className="text-ink-muted">Phone</dt>
            <dd>{card.case.phone_masked}</dd>
          </dl>
          <div className="mt-3">
            <Link className="text-sm text-accent-700 underline" to={`/cases/${card.case.id}`}>
              Open case
            </Link>
          </div>
        </Card>

        <Card title="Who was found">
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <dt className="text-ink-muted">Ref no</dt>
            <dd>{card.found_person.ref_no}</dd>
            <dt className="text-ink-muted">Name</dt>
            <dd>{card.found_person.name || 'Unknown'}</dd>
            <dt className="text-ink-muted">Approx age / sex</dt>
            <dd>
              {card.found_person.approx_age ?? 'Unknown'} · {card.found_person.sex}
            </dd>
            <dt className="text-ink-muted">Camp</dt>
            <dd>{card.found_person.camp_name}</dd>
            <dt className="text-ink-muted">Stated origin</dt>
            <dd>
              {card.found_person.stated_village || '—'}, {card.found_person.stated_district || '—'}
            </dd>
            <dt className="text-ink-muted">Clothing</dt>
            <dd>{card.found_person.clothing || '—'}</dd>
            <dt className="text-ink-muted">Marks</dt>
            <dd>{card.found_person.marks || '—'}</dd>
          </dl>
          <div className="mt-3">
            <Link
              className="text-sm text-accent-700 underline"
              to={`/found/${card.found_person.id}`}
            >
              Open found person record
            </Link>
          </div>
        </Card>
      </div>

      <Card title={`Match score (${pct}%)`}>
        <div
          className="mb-3 h-2.5 w-full overflow-hidden rounded bg-paper"
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Match score ${pct}%`}
        >
          <div className="h-full bg-accent-700" style={{ width: `${pct}%` }} />
        </div>
        <dl className="space-y-1.5 text-sm">
          {Object.entries(card.factors).map(([key, factor]) => {
            const strong = factor.score >= 0.8;
            return (
              <div
                key={key}
                className={`flex flex-wrap justify-between gap-2 rounded px-2 py-1 ${strong ? 'bg-accent-50' : ''}`}
              >
                <dt className="font-medium">{FACTOR_LABELS[key] ?? key}</dt>
                <dd>{factor.reason}</dd>
              </div>
            );
          })}
        </dl>
      </Card>

      <Card title="Verification timeline">
        {!card.verifications.length ? (
          <EmptyState
            title="No verification questions yet"
            description="Verification questions and family replies will appear here."
          />
        ) : (
          <ol className="space-y-3">
            {card.verifications.map((v) => (
              <li key={v.id} className="space-y-1 rounded border border-line p-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">Topic: {v.topic}</span>
                  <StatusChip tone={gradeTone[v.result]}>{v.result.replace('_', ' ')}</StatusChip>
                </div>
                <p>
                  <span className="text-ink-muted">Question:</span> {v.question_text}
                </p>
                <p>
                  <span className="text-ink-muted">Family reply:</span>{' '}
                  {v.reply_text ?? 'Waiting for reply'}
                </p>
                {v.claimed_value && (
                  <p>
                    <span className="text-ink-muted">Extracted claim:</span> {v.claimed_value}
                  </p>
                )}
                <p className="text-xs text-ink-muted">
                  Asked {new Date(v.asked_at).toLocaleString()}
                  {v.graded_at ? ` · Graded ${new Date(v.graded_at).toLocaleString()}` : ''}
                </p>
              </li>
            ))}
          </ol>
        )}
      </Card>

      {card.approvals.length > 0 && (
        <Card title="Coordinator decisions">
          <ul className="space-y-2 text-sm">
            {card.approvals.map((a) => (
              <li key={a.id} className="rounded border border-line p-2.5">
                <span className="font-semibold">{a.decided_by_name}</span> ·{' '}
                <StatusChip
                  tone={
                    a.decision === 'approved' ? 'ok' : a.decision === 'rejected' ? 'danger' : 'warn'
                  }
                >
                  {a.decision.replace('_', ' ')}
                </StatusChip>
                {a.meet_at && (
                  <span className="ml-2 text-ink-muted">
                    Meet: {new Date(a.meet_at).toLocaleString()}
                  </span>
                )}
                {a.note && <p className="mt-1 text-ink-muted">{a.note}</p>}
                <p className="text-xs text-ink-muted">{new Date(a.created_at).toLocaleString()}</p>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {awaitingDecision && (
        <Card title="Coordinator decision">
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-3 rounded border border-line p-4">
              <h3 className="font-semibold">Approve reunion</h3>
              <div>
                <label htmlFor="meet-at" className="mb-1 block text-sm font-medium">
                  Meet date & time (within 7 days)
                </label>
                <input
                  id="meet-at"
                  type="datetime-local"
                  value={meetAt}
                  onChange={(e) => {
                    setMeetAt(e.target.value);
                  }}
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm"
                />
              </div>
              <TextArea
                label="Approval note (optional)"
                value={approveNote}
                onChange={(e) => {
                  setApproveNote(e.target.value);
                }}
              />
              <div className="rounded bg-paper p-3 text-xs">
                <p className="mb-1 font-medium text-ink-muted">SMS preview to family:</p>
                <p>{smsPreview}</p>
              </div>
              <Button
                disabled={!meetAt}
                loading={decide.isPending && pendingAction === 'approved'}
                onClick={() => {
                  setPendingAction('approved');
                }}
              >
                Approve reunion
              </Button>
            </div>

            <div className="space-y-3 rounded border border-line p-4">
              <h3 className="font-semibold">Ask another question or reject</h3>
              <TextArea
                label="Reason / note (required for ask another or reject)"
                value={actionNote}
                onChange={(e) => {
                  setActionNote(e.target.value);
                }}
              />
              {card.remaining_facts_count === 0 && (
                <p className="text-xs text-warn">
                  Ask another question is disabled because no unused private facts remain for this
                  person.
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="secondary"
                  disabled={card.remaining_facts_count === 0 || !actionNote.trim()}
                  loading={decide.isPending && pendingAction === 'more_info'}
                  onClick={() => {
                    setPendingAction('more_info');
                  }}
                >
                  Ask another question
                </Button>
                <Button
                  variant="danger"
                  disabled={!actionNote.trim()}
                  loading={decide.isPending && pendingAction === 'rejected'}
                  onClick={() => {
                    setPendingAction('rejected');
                  }}
                >
                  Reject
                </Button>
              </div>
            </div>
          </div>
        </Card>
      )}

      <ConfirmDialog
        open={pendingAction !== null}
        title={
          pendingAction === 'approved'
            ? 'Confirm reunion approval'
            : pendingAction === 'rejected'
              ? 'Reject this match candidate'
              : 'Ask another verification question'
        }
        description={
          pendingAction === 'approved'
            ? 'This records your approval. Once required approvals are met, the family receives the camp, meet time, and a one-time pickup code.'
            : pendingAction === 'rejected'
              ? 'The family will receive a neutral update that the search continues.'
              : 'The Verification Agent will ask one more private-fact question.'
        }
        confirmLabel="Confirm"
        onCancel={() => {
          setPendingAction(null);
        }}
        onConfirm={() => void confirmDecision()}
      />
    </div>
  );
}
