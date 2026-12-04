import { zodResolver } from '@hookform/resolvers/zod';
import { useFieldArray, useForm, useWatch } from 'react-hook-form';
import { useNavigate } from 'react-router';
import { useAuth } from '../../auth/auth-context';
import { Button, Card, PageHeader, SelectField } from '../../components/ui';
import { useCamps } from '../admin/api';
import { useRegisterFoundPerson } from './api';
import { applyServerErrors } from './form-errors';
import { PersonFields } from './PersonFields';
import { registerSchema, emptyPerson, toCreateInput, type RegisterFormValues } from './schema';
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
        <Card title="Private facts">
          <p className="mb-4 text-sm text-ink-muted">
            Families will be asked about the topic. The answer is stored encrypted and is never
            shown again.
          </p>
          {factsError && (
            <p role="alert" className="text-danger">
              {factsError}
            </p>
          )}
          <div className="space-y-4">
            {facts.fields.map((field, index) => (
              <div
                className="grid gap-3 rounded border border-line p-3 sm:grid-cols-2"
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
                <Button
                  variant="ghost"
                  onClick={() => {
                    facts.remove(index);
                  }}
                >
                  Remove fact
                </Button>
              </div>
            ))}
          </div>
          <Button
            variant="secondary"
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
        <Button type="submit" loading={mutation.isPending}>
          Register person
        </Button>
      </form>
    </div>
  );
}
