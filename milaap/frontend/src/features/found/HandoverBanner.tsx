import { useState } from 'react';
import { Link } from 'react-router';
import { ApiError } from '../../api/client';
import { Button, Card, ConfirmDialog, StatusChip, TextArea, TextField } from '../../components/ui';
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
      actions={
        <StatusChip
          tone={
            reunification.status === 'completed'
              ? 'ok'
              : reunification.status === 'scheduled'
                ? 'info'
                : 'warn'
          }
        >
          {reunification.status.replace('_', ' ')}
        </StatusChip>
      }
    >
      <div className="space-y-3 text-sm">
        <p>
          Case{' '}
          <Link
            className="font-medium text-accent-700 underline"
            to={`/cases/${reunification.case_id}`}
          >
            {reunification.case_no}
          </Link>{' '}
          · Meet time: <strong>{formatDateTime(reunification.meet_at)}</strong> at{' '}
          {reunification.camp_name}
        </p>

        {reunification.status === 'no_show' && (
          <p role="status" className="rounded bg-amber-50 p-3 text-warn">
            Marked as no-show (24 hours past meet time). A coordinator must review this case.
          </p>
        )}

        {reunification.status === 'cancelled' && (
          <p role="status" className="rounded bg-paper p-3 text-ink-muted">
            This scheduled reunification was cancelled.
          </p>
        )}

        {(reunification.status === 'completed' || completedMsg) && (
          <p role="status" className="rounded bg-accent-50 p-3 text-accent-700">
            {completedMsg ??
              `Handover completed${reunification.completed_at ? ` on ${formatDateTime(reunification.completed_at)}` : ''}.`}
          </p>
        )}

        {reunification.status === 'scheduled' && (
          <>
            {reunification.failed_code_attempts >= 5 ? (
              <p role="alert" className="rounded bg-red-50 p-3 text-danger">
                Handover locked after 5 failed pickup code attempts. A coordinator must review this
                case.
              </p>
            ) : (
              <form className="space-y-3" onSubmit={(e) => void handleComplete(e)}>
                <TextField
                  label="6-digit pickup code"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  maxLength={6}
                  placeholder="123456"
                  value={code}
                  error={codeError ?? undefined}
                  onChange={(e) => {
                    setCode(e.target.value.replace(/\D/g, '').slice(0, 6));
                  }}
                />
                {reunification.failed_code_attempts > 0 && !codeError && (
                  <p className="text-xs text-warn">
                    {5 - reunification.failed_code_attempts} attempt(s) remaining.
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" loading={complete.isPending}>
                    Complete handover
                  </Button>
                  {isLead && (
                    <Button
                      type="button"
                      variant="danger"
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
