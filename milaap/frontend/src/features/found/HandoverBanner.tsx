import { CalendarClock, CheckCircle2, KeyRound, MapPin, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';
import { ApiError } from '../../api/client';
import {
  Button,
  Callout,
  Card,
  ConfirmDialog,
  StatusChip,
  TextArea,
  TextField,
} from '../../components/ui';
import { useCancelReunification, useCompleteHandover, useReunifications } from '../approvals/api';
import { formatDateTime } from './labels';

export function HandoverBanner({
  personId,
  campId,
  isLead,
}: {
  personId: string;
  campId: string;
  isLead: boolean;
}) {
  const reunQuery = useReunifications({ camp_id: campId });
  const reunification = (reunQuery.data ?? []).find((r) => r.found_person_id === personId);

  if (!reunification) return null;

  return <HandoverCard reunification={reunification} isLead={isLead} />;
}

function HandoverCard({
  reunification,
  isLead,
}: {
  reunification: NonNullable<ReturnType<typeof useReunifications>['data']>[number];
  isLead: boolean;
}) {
  const complete = useCompleteHandover(reunification.id);
  const cancel = useCancelReunification(reunification.id);
  const [code, setCode] = useState('');
  const [codeError, setCodeError] = useState<string | null>(null);
  const [completedMsg, setCompletedMsg] = useState<string | null>(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelNote, setCancelNote] = useState('');

  async function handleComplete(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setCodeError(null);
    if (!/^\d{6}$/.test(code.trim())) {
      setCodeError('Enter the 6-digit numeric pickup code.');
      return;
    }
    try {
      await complete.mutateAsync(code.trim());
      setCode('');
      setCompletedMsg('Handover completed. Family confirmation SMS queued.');
    } catch (err) {
      if (err instanceof ApiError) {
        setCodeError(err.message);
      } else {
        setCodeError('Could not complete handover.');
      }
    }
  }

  return (
    <Card
      title="Reunification handover"
      subtitle="Verify the family's 6-digit pickup code and ID before releasing"
      className={
        reunification.status === 'scheduled'
          ? 'border-accent-600/50 bg-accent-50/35'
          : reunification.status === 'completed'
            ? 'border-ok/30 bg-ok-soft/40'
            : undefined
      }
      actions={<StatusChip status={reunification.status} />}
    >
      <div className="space-y-4 text-sm">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-line bg-surface p-3.5">
          <span>
            Case:{' '}
            <Link
              className="font-semibold text-accent-700 underline tabular-nums"
              to={`/cases/${reunification.case_id}`}
            >
              {reunification.case_no}
            </Link>
          </span>
          <span className="inline-flex items-center gap-1.5 text-ink">
            <CalendarClock aria-hidden="true" className="size-4 text-accent-700" />
            <strong className="tabular-nums">{formatDateTime(reunification.meet_at)}</strong>
          </span>
          <span className="inline-flex items-center gap-1.5 text-ink-muted">
            <MapPin aria-hidden="true" className="size-4" />
            {reunification.camp_name}
          </span>
        </div>

        {reunification.status === 'no_show' && (
          <Callout tone="warn" role="status">
            Marked as no-show (24 hours past meet time). A coordinator must review this case.
          </Callout>
        )}

        {reunification.status === 'cancelled' && (
          <Callout tone="info" role="status">
            This scheduled reunification was cancelled.
          </Callout>
        )}

        {(reunification.status === 'completed' || completedMsg) && (
          <Callout tone="ok" role="status">
            <span className="inline-flex items-center gap-2 font-medium">
              <CheckCircle2 aria-hidden="true" className="size-4 shrink-0" />
              {completedMsg ??
                `Handover completed${reunification.completed_at ? ` on ${formatDateTime(reunification.completed_at)}` : ''}.`}
            </span>
          </Callout>
        )}

        {reunification.status === 'scheduled' && (
          <>
            {reunification.failed_code_attempts >= 5 ? (
              <Callout tone="danger" role="alert" title="Handover locked">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldAlert aria-hidden="true" className="size-4 shrink-0" />
                  Handover locked after 5 failed pickup code attempts. A coordinator must review this
                  case.
                </span>
              </Callout>
            ) : (
              <form className="space-y-3" onSubmit={(e) => void handleComplete(e)}>
                <div className="max-w-xs">
                  <TextField
                    label="6-digit pickup code"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    maxLength={6}
                    placeholder="123456"
                    leading={<KeyRound className="size-4" />}
                    className="font-mono"
                    value={code}
                    error={codeError ?? undefined}
                    onChange={(e) => {
                      setCode(e.target.value.replace(/\D/g, '').slice(0, 6));
                    }}
                  />
                </div>
                {reunification.failed_code_attempts > 0 && !codeError && (
                  <p className="text-xs font-medium text-warn tabular-nums">
                    {5 - reunification.failed_code_attempts} attempt(s) remaining.
                  </p>
                )}
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button type="submit" size="lg" loading={complete.isPending}>
                    Complete handover
                  </Button>
                  {isLead && (
                    <Button
                      type="button"
                      variant="danger"
                      size="lg"
                      onClick={() => {
                        setCancelOpen(true);
                      }}
                    >
                      Cancel reunification
                    </Button>
                  )}
                </div>
              </form>
            )}
          </>
        )}
      </div>

      <ConfirmDialog
        open={cancelOpen}
        title="Cancel scheduled reunification?"
        description="A reason is required and the case will be escalated to a coordinator."
        confirmLabel="Cancel reunification"
        tone="danger"
        busy={cancel.isPending}
        error={!cancelNote.trim() ? 'Enter a reason.' : undefined}
        onCancel={() => {
          setCancelOpen(false);
        }}
        onConfirm={() => {
          if (cancelNote.trim()) {
            void cancel.mutateAsync(cancelNote.trim()).then(() => {
              setCancelOpen(false);
            });
          }
        }}
      >
        <TextArea
          label="Reason"
          value={cancelNote}
          onChange={(e) => {
            setCancelNote(e.target.value);
          }}
        />
      </ConfirmDialog>
    </Card>
  );
}
