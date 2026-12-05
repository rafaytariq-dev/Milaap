import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { useLocation, useParams } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import {
  Button,
  Card,
  ConfirmDialog,
  ErrorState,
  PageHeader,
  SelectField,
  Skeleton,
  StatusChip,
  TextArea,
} from '../../components/ui';
import {
  useAddFact,
  useChangeStatus,
  useDeleteFact,
  useFoundPerson,
  useUpdateFoundPerson,
} from './api';
import { formatAge, formatDateTime, SEX_LABELS, STATUS_LABELS, STATUS_TONES } from './labels';
import { PersonFields } from './PersonFields';
import {
  factSchema,
  personSchema,
  toPersonFormValues,
  toPersonInput,
  type FactFormValues,
  type PersonFormValues,
} from './schema';
import { SecretField } from './SecretField';
import { TopicField } from './TopicField';
import { HandoverBanner } from './HandoverBanner';

export function FoundDetailPage() {
  const { id = '' } = useParams();
  const { user } = useAuth();
  const location = useLocation();
  const lead = user?.role !== 'volunteer';
  const query = useFoundPerson(id);
  const update = useUpdateFoundPerson(id);
  const addFact = useAddFact(id);
  const removeFact = useDeleteFact(id);
  const change = useChangeStatus(id);
  const [editing, setEditing] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [statusOpen, setStatusOpen] = useState(false);
  const [note, setNote] = useState('');
  const [nextStatus, setNextStatus] = useState<'reunited' | 'transferred'>('reunited');
  const editForm = useForm<PersonFormValues>({
    resolver: zodResolver(personSchema),
    values: query.data ? toPersonFormValues(query.data) : undefined,
  });
  const editNameUnknown = useWatch({ control: editForm.control, name: 'nameUnknown' });
  const editAge = useWatch({ control: editForm.control, name: 'approx_age' });
  const factForm = useForm<FactFormValues>({
    resolver: zodResolver(factSchema),
    defaultValues: { topic: '', answer: '' },
  });
  if (query.isLoading) return <Skeleton label="Loading found person" lines={8} />;
  if (query.isError || !query.data)
    return (
      <ErrorState message="Could not load this record." onRetry={() => void query.refetch()} />
    );
  const person = query.data;
  const submitEdit = editForm.handleSubmit(async (values) => {
    await update.mutateAsync(toPersonInput(values));
    setEditing(false);
  });
  const submitFact = factForm.handleSubmit(async (values) => {
    await addFact.mutateAsync(values);
    factForm.reset();
  });
  return (
    <div className="space-y-5">
      <PageHeader
        title={person.ref_no}
        description={`Registered by ${person.registered_by_name} at ${person.camp_name} on ${formatDateTime(person.created_at)}`}
        actions={
          <StatusChip tone={STATUS_TONES[person.status]}>{STATUS_LABELS[person.status]}</StatusChip>
        }
      />
      {(location.state as { success?: string } | null)?.success && (
        <p role="status" className="rounded bg-accent-50 p-3 text-accent-700">
          Person registered successfully.
        </p>
      )}
      <HandoverBanner personId={person.id} campId={person.camp_id} isLead={lead} />
      <Card
        title="Details"
        actions={
          <Button
            variant="secondary"
            onClick={() => {
              setEditing(!editing);
            }}
          >
            {editing ? 'Cancel edit' : 'Edit'}
          </Button>
        }
      >
        {editing ? (
          <form className="space-y-4" onSubmit={(event) => void submitEdit(event)}>
            <PersonFields
              register={(name) => editForm.register(name)}
              errors={editForm.formState.errors}
              nameUnknown={editNameUnknown}
              ageKnown={Boolean(editAge)}
            />
            <Button type="submit" loading={update.isPending}>
              Save changes
            </Button>
          </form>
        ) : (
          <dl className="grid gap-3 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-ink-muted">Name</dt>
              <dd>{person.name || 'Name unknown'}</dd>
            </div>
            <div>
              <dt className="text-sm text-ink-muted">Age and sex</dt>
              <dd>
                {formatAge(person.approx_age, person.age_is_estimate)} · {SEX_LABELS[person.sex]}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-ink-muted">Origin</dt>
              <dd>
                {person.stated_village || '—'}, {person.stated_district || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-ink-muted">Clothing</dt>
              <dd>{person.clothing || '—'}</dd>
            </div>
            <div>
              <dt className="text-sm text-ink-muted">Marks</dt>
              <dd>{person.marks || '—'}</dd>
            </div>
            <div>
              <dt className="text-sm text-ink-muted">Notes</dt>
              <dd>{person.notes || '—'}</dd>
            </div>
          </dl>
        )}
      </Card>
      <Card title="Private facts">
        <ul className="mb-5 space-y-2">
          {person.facts.map((fact) => (
            <li
              className="flex items-center justify-between rounded border border-line p-3"
              key={fact.id}
            >
              <div>
                <p className="font-medium">{fact.topic}</p>
                <p className="text-sm text-ink-muted">Answer stored securely</p>
              </div>
              {lead && (
                <Button
                  variant="danger"
                  onClick={() => {
                    setDeleteId(fact.id);
                  }}
                >
                  Delete
                </Button>
              )}
            </li>
          ))}
        </ul>
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event) => void submitFact(event)}>
          <TopicField
            label="New fact topic"
            error={factForm.formState.errors.topic?.message}
            {...factForm.register('topic')}
          />
          <SecretField
            label="Answer"
            error={factForm.formState.errors.answer?.message}
            {...factForm.register('answer')}
          />
          <Button type="submit" loading={addFact.isPending}>
            Add fact
          </Button>
        </form>
      </Card>
      {lead && person.status === 'in_care' && (
        <Button
          onClick={() => {
            setStatusOpen(true);
          }}
        >
          Change status
        </Button>
      )}
      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete private fact?"
        description="The stored answer will also be deleted."
        tone="danger"
        confirmLabel="Delete"
        busy={removeFact.isPending}
        onConfirm={() => {
          if (deleteId)
            void removeFact.mutateAsync(deleteId).then(() => {
              setDeleteId(null);
            });
        }}
        onCancel={() => {
          setDeleteId(null);
        }}
      />
      <ConfirmDialog
        open={statusOpen}
        title="Change status"
        description="A note is required for the audit trail."
        confirmLabel="Change status"
        error={!note.trim() ? 'Enter a note.' : undefined}
        busy={change.isPending}
        onConfirm={() => {
          if (note.trim())
            void change.mutateAsync({ status: nextStatus, note }).then(() => {
              setStatusOpen(false);
            });
        }}
        onCancel={() => {
          setStatusOpen(false);
        }}
      >
        <SelectField
          label="New status"
          value={nextStatus}
          onChange={(event) => {
            setNextStatus(event.target.value as 'reunited' | 'transferred');
          }}
          options={[
            { value: 'reunited', label: 'Reunited' },
            { value: 'transferred', label: 'Transferred' },
          ]}
        />
        <TextArea
          label="Note"
          value={note}
          onChange={(event) => {
            setNote(event.target.value);
          }}
        />
      </ConfirmDialog>
    </div>
  );
}
