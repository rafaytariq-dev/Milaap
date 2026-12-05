import {
  ArrowUpRight,
  CalendarClock,
  Check,
  HelpCircle,
  Lock,
  MessageSquare,
  Minus,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router';
import { ApiError } from '../../api/client';
import {
  Badge,
  Button,
  Callout,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  PageHeader,
  ScoreBar,
  ScoreRing,
  Skeleton,
  StatusChip,
  TextArea,
} from '../../components/ui';
import { formatKarachiTime, formatRelativeTime } from '../../lib/datetime';
import { useDecideMatch, useMatchCard } from './api';
import type { ApprovalDecision } from './types';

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

type FieldState = 'match' | 'partial' | 'mismatch' | 'unknown';

function compareText(a: string | null | undefined, b: string | null | undefined): FieldState {
  const sa = (a ?? '').trim().toLowerCase();
  const sb = (b ?? '').trim().toLowerCase();
  if (!sa || !sb) return 'unknown';
  if (sa === sb) return 'match';
  if (sa.includes(sb) || sb.includes(sa)) return 'partial';
  return 'mismatch';
}

function compareAge(a: number | null, b: number | null): FieldState {
  if (a === null || b === null) return 'unknown';
  const diff = Math.abs(a - b);
  if (diff <= 1) return 'match';
  if (diff <= 3) return 'partial';
  return 'mismatch';
}

function FieldBadge({ state }: { state: FieldState }) {
  if (state === 'match') {
    return (
      <span
        title="Matches"
        className="inline-flex size-6 items-center justify-center rounded-full bg-ok-soft text-ok"
      >
        <Check aria-hidden="true" className="size-3.5" />
      </span>
    );
  }
  if (state === 'partial') {
    return (
      <span
        title="Partial match"
        className="inline-flex size-6 items-center justify-center rounded-full bg-warn-soft text-warn"
      >
        <Minus aria-hidden="true" className="size-3.5" />
      </span>
    );
  }
  if (state === 'mismatch') {
    return (
      <span
        title="Differs"
        className="inline-flex size-6 items-center justify-center rounded-full bg-danger-soft text-danger"
      >
        <X aria-hidden="true" className="size-3.5" />
      </span>
    );
  }
  return (
    <span
      title="Incomplete"
      className="inline-flex size-6 items-center justify-center rounded-full bg-stone text-ink-muted"
    >
      <HelpCircle aria-hidden="true" className="size-3.5" />
    </span>
  );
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
  const approvalCount = card.approvals.filter((a) => a.decision === 'approved').length;

  const comparisonRows = [
    {
      label: 'Name',
      family: card.case.name || 'Unknown',
      found: card.found_person.name || 'Unknown',
      state: compareText(card.case.name, card.found_person.name),
    },
    {
      label: 'Age / sex',
      family: `${card.case.age_years ?? 'Unknown'} · ${card.case.sex}`,
      found: `${card.found_person.approx_age ?? 'Unknown'}${card.found_person.age_is_estimate ? ' (est.)' : ''} · ${card.found_person.sex}`,
      state: compareAge(card.case.age_years, card.found_person.approx_age),
    },
    {
      label: 'Origin',
      family: `${card.case.origin_village || '—'}, ${card.case.origin_district || '—'}`,
      found: `${card.found_person.stated_village || '—'}, ${card.found_person.stated_district || '—'}`,
      state: compareText(
        card.case.origin_village ?? card.case.origin_district,
        card.found_person.stated_village ?? card.found_person.stated_district,
      ),
    },
    {
      label: 'Clothing',
      family: card.case.clothing || '—',
      found: card.found_person.clothing || '—',
      state: compareText(card.case.clothing, card.found_person.clothing),
    },
    {
      label: 'Marks',
      family: card.case.marks || '—',
      found: card.found_person.marks || '—',
      state: compareText(card.case.marks, card.found_person.marks),
    },
  ];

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
    <div className="space-y-6">
      <PageHeader
        eyebrow="Coordinator Match Review"
        title={
          <span className="tabular-nums">
            Match card · {card.case.case_no} ↔ {card.found_person.ref_no}
          </span>
        }
        description={`Score ${pct}% · ${card.found_person.camp_name} · Case ${card.case.status.replaceAll('_', ' ')}`}
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <ScoreRing score={card.score} size={56} />
            <StatusChip status={card.status} />
            {card.needs_second_approval && (
              <Badge tone="warn" icon={<Users className="size-3.5" />}>
                Under 5 · {approvalCount}/2 coordinators
              </Badge>
            )}
          </div>
        }
      />

      {card.needs_second_approval && awaitingDecision && (
        <Callout tone="warn" title="Two-coordinator safeguarding rule">
          Because this child is under 5 years old, two different coordinators must approve before
          the pickup code SMS is sent ({approvalCount}/2 recorded).
        </Callout>
      )}

      {actionMessage && (
        <Callout tone="ok" role="status">
          {actionMessage}
        </Callout>
      )}
      {actionError && (
        <Callout tone="danger" role="alert">
          {actionError}
        </Callout>
      )}

      {/* Side-by-side aligned comparison */}
      <Card title="Side-by-side comparison">
        <div className="grid gap-3 border-b border-line pb-3 text-sm font-semibold sm:grid-cols-12">
          <div className="text-ink-muted sm:col-span-2">Field</div>
          <div className="flex items-center justify-between text-ink sm:col-span-4">
            <span>What the family said</span>
            <Link
              className="inline-flex items-center gap-1 text-xs font-medium text-accent-700 underline"
              to={`/cases/${card.case.id}`}
            >
              Open case
              <ArrowUpRight aria-hidden="true" className="size-3" />
            </Link>
          </div>
          <div className="hidden text-center text-xs text-ink-muted sm:col-span-2 sm:block">
            Match
          </div>
          <div className="flex items-center justify-between text-ink sm:col-span-4">
            <span>Who was found</span>
            <Link
              className="inline-flex items-center gap-1 text-xs font-medium text-accent-700 underline"
              to={`/found/${card.found_person.id}`}
            >
              Open found person record
              <ArrowUpRight aria-hidden="true" className="size-3" />
            </Link>
          </div>
        </div>

        <ul className="divide-y divide-line">
          {comparisonRows.map((row) => (
            <li
              key={row.label}
              className="grid items-center gap-2 py-3 text-sm sm:grid-cols-12"
            >
              <div className="font-medium text-ink-muted sm:col-span-2">{row.label}</div>
              <div className="rounded-lg bg-paper/70 px-3 py-2 text-ink sm:col-span-4">
                {row.family}
              </div>
              <div className="flex justify-start sm:col-span-2 sm:justify-center">
                <FieldBadge state={row.state} />
              </div>
              <div className="rounded-lg bg-accent-50/50 px-3 py-2 text-ink sm:col-span-4">
                {row.found}
              </div>
            </li>
          ))}
        </ul>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3 text-xs text-ink-muted">
          <span>
            Last seen: <strong className="text-ink">{card.case.last_seen_place || '—'}</strong> ·
            Phone: <span className="font-mono">{card.case.phone_masked}</span>
          </span>
          <span>
            Registered at <strong className="text-ink">{card.found_person.camp_name}</strong>
          </span>
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={`Match score (${pct}%)`} subtitle="Deterministic weighted scoring">
          <ScoreBar score={card.score} label={`Match score ${pct}%`} className="mb-4" />
          <dl className="space-y-2 text-sm">
            {Object.entries(card.factors).map(([key, factor]) => {
              const strong = factor.score >= 0.8;
              return (
                <div
                  key={key}
                  className={`flex flex-wrap justify-between gap-2 rounded-xl border px-3 py-2 ${
                    strong ? 'border-accent-100 bg-accent-50/70' : 'border-line bg-paper/40'
                  }`}
                >
                  <dt className="font-medium text-ink">{FACTOR_LABELS[key] ?? key}</dt>
                  <dd className="text-ink-muted">{factor.reason}</dd>
                </div>
              );
            })}
          </dl>
        </Card>

        <Card title="Verification timeline" subtitle="Private-fact Q&A">
          <Callout tone="privacy" className="mb-4">
            <span className="inline-flex items-center gap-1.5 font-medium">
              <Lock aria-hidden="true" className="size-3.5" />
              The stored answer is encrypted and never shown. The AI never saw it.
            </span>
          </Callout>

          {!card.verifications.length ? (
            <EmptyState
              title="No verification questions yet"
              description="Verification questions and family replies will appear here."
            />
          ) : (
            <ol className="space-y-3">
              {card.verifications.map((v) => (
                <li
                  key={v.id}
                  className="space-y-2 rounded-xl border border-line bg-paper/50 p-3.5 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-ink">Topic: {v.topic}</span>
                    <StatusChip status={v.result} />
                  </div>
                  <p className="text-ink">
                    <span className="text-ink-muted">Question:</span> {v.question_text}
                  </p>
                  <p className="text-ink">
                    <span className="text-ink-muted">Family reply:</span>{' '}
                    {v.reply_text ?? 'Waiting for reply'}
                  </p>
                  {v.claimed_value && (
                    <p className="text-ink">
                      <span className="text-ink-muted">Extracted claim:</span>{' '}
                      <Badge tone="agent">{v.claimed_value}</Badge>
                    </p>
                  )}
                  <p
                    className="text-xs text-ink-muted tabular-nums"
                    title={formatKarachiTime(v.asked_at)}
                  >
                    Asked {formatRelativeTime(v.asked_at)}
                    {v.graded_at ? ` · Graded ${formatRelativeTime(v.graded_at)}` : ''}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>

      {card.approvals.length > 0 && (
        <Card title="Coordinator decisions">
          <ul className="space-y-2 text-sm">
            {card.approvals.map((a) => (
              <li
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-paper/50 p-3"
              >
                <div>
                  <span className="font-semibold text-ink">{a.decided_by_name}</span>
                  {a.meet_at && (
                    <span className="ml-2 text-ink-muted tabular-nums">
                      · Meet {formatKarachiTime(a.meet_at)}
                    </span>
                  )}
                  {a.note && <p className="mt-1 text-ink-muted">{a.note}</p>}
                </div>
                <div className="flex items-center gap-2">
                  <StatusChip status={a.decision === 'more_info' ? 'partial' : a.decision}>
                    {a.decision.replace('_', ' ')}
                  </StatusChip>
                  <span
                    className="text-xs text-ink-muted tabular-nums"
                    title={formatKarachiTime(a.created_at)}
                  >
                    {formatRelativeTime(a.created_at)}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {awaitingDecision && (
        <Card
          title="Coordinator decision"
          subtitle="Review consequences carefully before confirming"
          className="border-accent-600/40"
        >
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-3.5 rounded-xl border border-accent-100 bg-accent-50/45 p-4">
              <div className="flex items-center gap-2">
                <ShieldCheck aria-hidden="true" className="size-4 text-accent-700" />
                <h3 className="font-semibold text-ink">Approve reunion</h3>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Approve: once required approvals are met, the family receives the camp, meet time,
                and a one-time 6-digit pickup code by SMS.
              </p>
              <div>
                <label htmlFor="meet-at" className="mb-1 flex items-center gap-1.5 text-sm font-medium">
                  <CalendarClock aria-hidden="true" className="size-4 text-ink-muted" />
                  Meet date &amp; time (within 7 days)
                </label>
                <input
                  id="meet-at"
                  type="datetime-local"
                  value={meetAt}
                  onChange={(e) => {
                    setMeetAt(e.target.value);
                  }}
                  className="min-h-11 w-full rounded-[10px] border border-line-strong bg-surface px-3 py-2 text-sm"
                />
              </div>
              <TextArea
                label="Approval note (optional)"
                value={approveNote}
                onChange={(e) => {
                  setApproveNote(e.target.value);
                }}
              />
              <div className="rounded-xl border border-line bg-surface p-3 text-xs">
                <p className="mb-1 flex items-center gap-1.5 font-semibold text-ink-muted">
                  <MessageSquare aria-hidden="true" className="size-3.5 text-accent-700" />
                  SMS preview to family (Roman Urdu):
                </p>
                <p className="leading-relaxed text-ink">{smsPreview}</p>
              </div>
              <Button
                size="lg"
                className="w-full sm:w-auto"
                disabled={!meetAt}
                loading={decide.isPending && pendingAction === 'approved'}
                onClick={() => {
                  setPendingAction('approved');
                }}
              >
                Approve reunion
              </Button>
            </div>

            <div className="space-y-3.5 rounded-xl border border-line bg-paper/55 p-4">
              <h3 className="font-semibold text-ink">Ask another question or reject</h3>
              <p className="text-xs leading-relaxed text-ink-muted">
                Ask another question sends a new private-fact prompt. Reject notifies the family
                neutrally that the search continues without revealing camp details.
              </p>
              <TextArea
                label="Reason / note (required for ask another or reject)"
                value={actionNote}
                onChange={(e) => {
                  setActionNote(e.target.value);
                }}
              />
              {card.remaining_facts_count === 0 && (
                <Callout tone="warn">
                  Ask another question is disabled because no unused private facts remain for this
                  person.
                </Callout>
              )}
              <div className="flex flex-wrap gap-2 pt-1">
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
              ? 'Reject this possible match'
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
