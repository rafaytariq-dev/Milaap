import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { useNavigate } from 'react-router';
import { z } from 'zod';
import { ApiError } from '../../api/client';
import {
  Button,
  Callout,
  Card,
  PageHeader,
  SelectField,
  TextArea,
  TextField,
} from '../../components/ui';
import { useCreateCase } from './api';

const schema = z.object({
  phone: z
    .string()
    .regex(
      /^(?:\+?92|0)?3\d{9}$|^\+92 3\d{2} \d{7}$|^03\d{2}-\d{7}$/,
      'Enter a Pakistani mobile number.',
    ),
  name: z.string().max(120).optional(),
  age_years: z
    .string()
    .refine(
      (value) => !value || (Number(value) >= 0 && Number(value) <= 120),
      'Age must be from 0 to 120.',
    )
    .optional(),
  sex: z.enum(['male', 'female', 'unknown']),
  origin_village: z.string().max(120).optional(),
  origin_district: z.string().max(120).optional(),
  last_seen_place: z.string().max(240).optional(),
  clothing: z.string().max(1000).optional(),
  marks: z.string().max(1000).optional(),
  notes: z.string().max(2000).optional(),
});
type Values = z.infer<typeof schema>;

export function NewCasePage() {
  const navigate = useNavigate();
  const mutation = useCreateCase();
  const {
    register,
    handleSubmit,
    formState: { errors },
    setError,
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { sex: 'unknown' } });
  const submit = handleSubmit(async (values) => {
    try {
      const result = await mutation.mutateAsync({
        ...values,
        age_years: values.age_years ? Number(values.age_years) : undefined,
      });
      await navigate(`/cases/${result.id}`);
    } catch (error) {
      if (error instanceof ApiError && Array.isArray(error.details))
        for (const detail of error.details as { field: keyof Values; message: string }[])
          setError(detail.field, { message: detail.message });
    }
  });
  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Walk-in Intake"
        title="New report"
        description="Register a walk-in report and queue an acknowledgement SMS to the family."
      />
      <Callout tone="privacy">
        Reporter phone numbers are encrypted at rest and masked on screen by default.
      </Callout>
      <Card title="Missing person details">
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(event) => void submit(event)}>
          <TextField
            label="Phone"
            requiredMark
            placeholder="03001234567"
            error={errors.phone?.message}
            {...register('phone')}
          />
          <TextField label="Name" error={errors.name?.message} {...register('name')} />
          <TextField
            label="Age"
            type="number"
            error={errors.age_years?.message}
            {...register('age_years')}
          />
          <SelectField
            label="Sex"
            options={[
              { value: 'unknown', label: 'Unknown' },
              { value: 'male', label: 'Male' },
              { value: 'female', label: 'Female' },
            ]}
            {...register('sex')}
          />
          <TextField label="Village" {...register('origin_village')} />
          <TextField label="District" {...register('origin_district')} />
          <TextField label="Last seen place" {...register('last_seen_place')} />
          <TextField label="Clothing" {...register('clothing')} />
          <TextField label="Identifying marks" {...register('marks')} />
          <div className="sm:col-span-2">
            <TextArea label="Notes" {...register('notes')} />
          </div>
          {mutation.isError && (
            <p role="alert" className="text-danger sm:col-span-2">
              {mutation.error.message}
            </p>
          )}
          <div className="sm:col-span-2">
            <Button type="submit" size="lg" loading={mutation.isPending}>
              Create report
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
