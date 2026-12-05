import { zodResolver } from '@hookform/resolvers/zod';
import { Lock, Plus, Trash2 } from 'lucide-react';
import { useFieldArray, useForm, useWatch } from 'react-hook-form';
import { useNavigate } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import { Button, Callout, Card, PageHeader, SelectField } from '../../components/ui';
import { useCamps } from '../admin/api';
import { useRegisterFoundPerson } from './api';
import { applyServerErrors } from './form-errors';
import { PersonFields } from './PersonFields';
import { emptyPerson, registerSchema, toCreateInput, type RegisterFormValues } from './schema';
import { SecretField } from './SecretField';
import { TopicField } from './TopicField';

export function RegisterFoundPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const camps = useCamps();
  const mutation = useRegisterFoundPerson();
  const includeCamp = user?.role !== 'volunteer';
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema(includeCamp)),
    defaultValues: { ...emptyPerson, camp_id: '', facts: [] },
  });
  const facts = useFieldArray({ control, name: 'facts' });
  const age = useWatch({ control, name: 'approx_age' });
  const unknown = useWatch({ control, name: 'nameUnknown' });
  const factsError = errors.facts?.root?.message ?? errors.facts?.message;
  const assignedCamp = camps.data?.find((camp) => camp.id === user?.camp_id);
  const submit = handleSubmit(async (values) => {
    try {
      const person = await mutation.mutateAsync(toCreateInput(values, includeCamp));
      await navigate(`/found/${person.id}`, {
        state: { success: 'Person registered successfully.' },
      });
    } catch (error) {
      applyServerErrors(error, setError, ['camp_id', 'name', 'approx_age', 'facts']);
    }
  });
  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Camp Intake"
        title="Register found person"
        description="Record what is known without guessing."
      />
      <form className="space-y-5" onSubmit={(event) => void submit(event)}>
        <Card title="Person">
          <PersonFields
            register={(name) => register(name)}
            errors={errors}
            nameUnknown={unknown}
            ageKnown={Boolean(age)}
          />
          {includeCamp ? (
            <div className="mt-4">
              <SelectField
                label="Camp"
                requiredMark
                options={(camps.data ?? []).map((camp) => ({ value: camp.id, label: camp.name }))}
                error={errors.camp_id?.message}
                {...register('camp_id')}
              />
            </div>
          ) : (
            <p className="mt-4 text-sm text-ink-muted">
              Camp: {assignedCamp?.name ?? 'your assigned camp'} (fixed for your account).
            </p>
          )}
        </Card>
        <Card
          title="Private facts"
          actions={<Lock aria-hidden="true" className="size-4 text-accent-700" />}
        >
          <Callout tone="privacy" className="mb-4">
            Families will be asked about the topic. The answer is stored encrypted and is never
            shown again.
          </Callout>
          {factsError && (
            <p role="alert" className="mb-3 text-sm font-medium text-danger">
              {factsError}
            </p>
          )}
          <div className="space-y-4">
            {facts.fields.map((field, index) => (
              <div
                className="grid gap-3 rounded-xl border border-line bg-paper/55 p-3.5 sm:grid-cols-2"
                key={field.id}
              >
                <TopicField
                  label={`Fact ${index + 1} topic`}
                  error={errors.facts?.[index]?.topic?.message}
                  {...register(`facts.${index}.topic`)}
                />
                <SecretField
                  label={`Fact ${index + 1} answer`}
                  error={errors.facts?.[index]?.answer?.message}
                  {...register(`facts.${index}.answer`)}
                />
                <div className="sm:col-span-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    icon={<Trash2 className="size-3.5" />}
                    onClick={() => {
                      facts.remove(index);
                    }}
                  >
                    Remove fact
                  </Button>
                </div>
              </div>
            ))}
          </div>
          <Button
            variant="secondary"
            className="mt-3"
            icon={<Plus className="size-4" />}
            onClick={() => {
              facts.append({ topic: '', answer: '' });
            }}
          >
            Add private fact
          </Button>
        </Card>
        {mutation.isError && (
          <p role="alert" className="text-danger">
            {mutation.error.message}
          </p>
        )}
        <Button type="submit" size="lg" loading={mutation.isPending}>
          Register person
        </Button>
      </form>
    </div>
  );
}
