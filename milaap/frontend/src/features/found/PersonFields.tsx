import type { FieldErrors, UseFormRegisterReturn } from 'react-hook-form';
import { Checkbox, SelectField, TextArea, TextField } from '../../components/ui';
import { SEX_LABELS } from './labels';
import type { PersonFormValues } from './schema';

type PersonField = Exclude<keyof PersonFormValues, never>;

export interface PersonFieldsProps {
  register: (name: PersonField) => UseFormRegisterReturn;
  errors: FieldErrors<PersonFormValues>;
  nameUnknown: boolean;
  ageKnown: boolean;
}

const SEX_OPTIONS = (['female', 'male', 'unknown'] as const).map((value) => ({
  value,
  label: SEX_LABELS[value],
}));

/** The person's own details, shared by the register form and the edit form. */
export function PersonFields({ register, errors, nameUnknown, ageKnown }: PersonFieldsProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="flex flex-col gap-2 sm:col-span-2">
        <TextField
          label="Name"
          hint="As the person says it. Urdu script is fine."
          autoComplete="off"
          disabled={nameUnknown}
          error={errors.name?.message}
          {...register('name')}
        />
        <Checkbox label="Name not known" {...register('nameUnknown')} />
      </div>
      <div className="flex flex-col gap-2">
        <TextField
          label="Age (years)"
          inputMode="numeric"
          autoComplete="off"
          hint="Leave empty if not known."
          error={errors.approx_age?.message}
          {...register('approx_age')}
        />
        <Checkbox label="Estimated" {...register('age_is_estimate')} />
        {!ageKnown && (
          <Checkbox
            label="This is a child (under 18)"
            hint="Used only when the age is not known."
            {...register('is_minor')}
          />
        )}
      </div>
      <SelectField
        label="Sex"
        options={SEX_OPTIONS}
        error={errors.sex?.message}
        {...register('sex')}
      />
      <TextField
        label="Stated village or mohalla"
        autoComplete="off"
        error={errors.stated_village?.message}
        {...register('stated_village')}
      />
      <TextField
        label="Stated district"
        autoComplete="off"
        error={errors.stated_district?.message}
        {...register('stated_district')}
      />
      <TextArea
        className="sm:col-span-2"
        label="Clothing"
        rows={2}
        error={errors.clothing?.message}
        {...register('clothing')}
      />
      <TextArea
        className="sm:col-span-2"
        label="Identifying marks"
        hint="Scars, birthmarks, glasses, missing teeth…"
        rows={2}
        error={errors.marks?.message}
        {...register('marks')}
      />
      <TextArea
        className="sm:col-span-2"
        label="Notes"
        rows={3}
        error={errors.notes?.message}
        {...register('notes')}
      />
    </div>
  );
}
