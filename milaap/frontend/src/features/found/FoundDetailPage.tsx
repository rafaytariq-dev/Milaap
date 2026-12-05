import { zodResolver } from '@hookform/resolvers/zod';
import { Edit3, Lock, MapPin, Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { useLocation, useParams } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import {
  Avatar,
  Badge,
  Button,
  Callout,
  Card,
  ConfirmDialog,
  ErrorState,
  PageHeader,
  SelectField,
  Skeleton,
  StatusChip,
  TextArea,
  UrduText,
  hasUrdu,
} from '../../components/ui';
import {
  useAddFact,
  useChangeStatus,
  useDeleteFact,
  useFoundPerson,
  useUpdateFoundPerson,
} from './api';
import { HandoverBanner } from './HandoverBanner';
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
        eyebrow={
          <>
            <span>Found Person Record</span>
            {person.is_minor && <Badge tone="warn">Minor</Badge>}
          </>
        }
        title={
          <span className="flex items-center gap-3">
            <Avatar name={person.name} fallback="FP" size="lg" />
            <span>
              <span className="tabular-nums">{person.ref_no}</span>
              {person.name && (
                <span className="ml-2 text-ink-muted">
                  ·{' '}
                  {hasUrdu(person.name) ? <UrduText>{person.name}</UrduText> : person.name}
                </span>
              )}
            </span>
          </span>
        }
        description={
          <span className="inline-flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 font-medium text-ink">
              <MapPin aria-hidden="true" className="size-3.5 text-accent-700" />
              {person.camp_name}
            </span>
            <span aria-hidden="true">·</span>
            <span>
              Registered by {person.registered_by_name} on {formatDateTime(person.created_at)}
            </span>
          </span>
        }
        actions={
          <StatusChip tone={STATUS_TONES[person.status]}>{STATUS_LABELS[person.status]}</StatusChip>
        }
      />

      {(location.state as { success?: string } | null)?.success && (
        <Callout tone="ok" role="status">
          Person registered successfully.
        </Callout>
      )}

      <HandoverBanner personId={person.id} campId={person.camp_id} isLead={lead} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Card
          title="Details"
          actions={
            <Button
              variant="secondary"
              size="sm"
              icon={<Edit3 className="size-3.5" />}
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
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div className="rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-xs font-medium text-ink-muted">Name</dt>
                <dd className="mt-0.5 font-medium text-ink">
                  {person.name ? (
                    hasUrdu(person.name) ? (
                      <UrduText>{person.name}</UrduText>
                    ) : (
                      person.name
                    )
                  ) : (
                    'Name unknown'
                  )}
                </dd>
              </div>
              <div className="rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-xs font-medium text-ink-muted">Age and sex</dt>
                <dd className="mt-0.5 font-medium text-ink tabular-nums">
                  {formatAge(person.approx_age, person.age_is_estimate)} · {SEX_LABELS[person.sex]}
                </dd>
              </div>
              <div className="rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-xs font-medium text-ink-muted">Origin</dt>
                <dd className="mt-0.5 text-ink">
                  {person.stated_village || '—'}, {person.stated_district || '—'}
                </dd>
              </div>
              <div className="rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-xs font-medium text-ink-muted">Clothing</dt>
                <dd className="mt-0.5 text-ink">{person.clothing || '—'}</dd>
              </div>
              <div className="rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-xs font-medium text-ink-muted">Marks</dt>
                <dd className="mt-0.5 text-ink">{person.marks || '—'}</dd>
              </div>
              <div className="rounded-xl border border-line bg-paper/50 p-3">
                <dt className="text-xs font-medium text-ink-muted">Notes</dt>
                <dd className="mt-0.5 text-ink">{person.notes || '—'}</dd>
              </div>
            </dl>
          )}
        </Card>

        <Card
          title="Private facts"
          subtitle="Encrypted verification questions known only to the family"
          actions={<Lock aria-hidden="true" className="size-4 text-accent-700" />}
        >
          <ul className="mb-5 space-y-2.5">
            {person.facts.map((fact) => (
              <li
                className="flex items-center justify-between gap-3 rounded-xl border border-line bg-paper/55 p-3.5"
                key={fact.id}
              >
                <div className="flex items-start gap-2.5">
                  <Lock aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
                  <div>
                    <p className="font-medium text-ink">{fact.topic}</p>
                    <p className="text-xs text-ink-muted">Answer stored securely</p>
                  </div>
                </div>
                {lead && (
                  <Button
                    variant="danger"
                    size="sm"
                    icon={<Trash2 className="size-3.5" />}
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
          <form
            className="grid gap-3 border-t border-line pt-4 sm:grid-cols-2"
            onSubmit={(event) => void submitFact(event)}
          >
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
            <div className="sm:col-span-2">
              <Button type="submit" icon={<Plus className="size-4" />} loading={addFact.isPending}>
                Add fact
              </Button>
            </div>
          </form>
        </Card>
      </div>

      {lead && person.status === 'in_care' && (
        <div>
          <Button
            variant="secondary"
            onClick={() => {
              setStatusOpen(true);
            }}
          >
            Change status
          </Button>
        </div>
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
