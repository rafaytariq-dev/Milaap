/**
 * Form schemas mirroring the backend rules in backend/app/schemas/registry.py and
 * services/found_persons.py: lengths, age 0-100, answers 1-80 characters, and at least one
 * private fact for a child.
 */
import { z } from 'zod';
import type { FoundPersonCreate, PersonFieldsInput } from './types';

export const ADULT_AGE = 18;
export const MAX_FACTS = 10;

const optionalText = (max: number) => z.string().trim().max(max, `Use at most ${max} characters.`);

export const personSchema = z
  .object({
    nameUnknown: z.boolean(),
    name: optionalText(120),
    approx_age: z
      .string()
      .trim()
      .refine(
        (value) => value === '' || (/^\d{1,3}$/.test(value) && Number(value) <= 100),
        'Enter an age from 0 to 100, or leave it empty if not known.',
      ),
    age_is_estimate: z.boolean(),
    sex: z.enum(['male', 'female', 'unknown']),
    is_minor: z.boolean(),
    stated_village: optionalText(120),
    stated_district: optionalText(120),
    clothing: optionalText(500),
    marks: optionalText(500),
    notes: optionalText(500),
  })
  .superRefine((values, ctx) => {
    if (!values.nameUnknown && values.name === '') {
      ctx.addIssue({
        code: 'custom',
        path: ['name'],
        message: 'Enter the name, or tick "Name not known".',
      });
    }
  });

export type PersonFormValues = z.infer<typeof personSchema>;

export const factSchema = z.object({
  topic: z
    .string()
    .trim()
    .min(1, 'Choose or type a topic.')
    .max(120, 'Use at most 120 characters.'),
  answer: z.string().trim().min(1, 'Enter the answer.').max(80, 'Use at most 80 characters.'),
});

export type FactFormValues = z.infer<typeof factSchema>;

export function isMinor(values: Pick<PersonFormValues, 'approx_age' | 'is_minor'>): boolean {
  return values.approx_age.trim() === '' ? values.is_minor : Number(values.approx_age) < ADULT_AGE;
}

export function registerSchema(requireCamp: boolean) {
  return personSchema
    .and(
      z.object({
        camp_id: z.string(),
        facts: z.array(factSchema).max(MAX_FACTS, `Add at most ${MAX_FACTS} facts.`),
      }),
    )
    .superRefine((values, ctx) => {
      if (requireCamp && values.camp_id === '') {
        ctx.addIssue({ code: 'custom', path: ['camp_id'], message: 'Choose the camp.' });
      }
      if (isMinor(values) && values.facts.length === 0) {
        ctx.addIssue({
          code: 'custom',
          path: ['facts'],
          message: 'A child must have at least one private fact.',
        });
      }
    });
}

export type RegisterFormValues = z.infer<ReturnType<typeof registerSchema>>;

export const PERSON_FIELDS = [
  'name',
  'approx_age',
  'age_is_estimate',
  'sex',
  'is_minor',
  'stated_village',
  'stated_district',
  'clothing',
  'marks',
  'notes',
] as const;

export const emptyPerson: PersonFormValues = {
  nameUnknown: false,
  name: '',
  approx_age: '',
  age_is_estimate: true,
  sex: 'unknown',
  is_minor: false,
  stated_village: '',
  stated_district: '',
  clothing: '',
  marks: '',
  notes: '',
};

const orNull = (value: string) => (value.trim() === '' ? null : value.trim());

/** Form strings to the API's person fields. */
export function toPersonInput(values: PersonFormValues): PersonFieldsInput {
  const age = values.approx_age.trim();
  return {
    name: values.nameUnknown ? null : orNull(values.name),
    approx_age: age === '' ? null : Number(age),
    age_is_estimate: values.age_is_estimate,
    sex: values.sex,
    is_minor: isMinor(values),
    stated_village: orNull(values.stated_village),
    stated_district: orNull(values.stated_district),
    clothing: orNull(values.clothing),
    marks: orNull(values.marks),
    notes: orNull(values.notes),
  };
}

export function toCreateInput(values: RegisterFormValues, includeCamp: boolean): FoundPersonCreate {
  return {
    ...toPersonInput(values),
    ...(includeCamp ? { camp_id: values.camp_id } : {}),
    facts: values.facts.map((fact) => ({ topic: fact.topic.trim(), answer: fact.answer.trim() })),
  };
}

/** A stored record back into form strings, for the edit form. */
export function toPersonFormValues(person: PersonFieldsInput): PersonFormValues {
  return {
    nameUnknown: person.name === null,
    name: person.name ?? '',
    approx_age: person.approx_age === null ? '' : String(person.approx_age),
    age_is_estimate: person.age_is_estimate,
    sex: person.sex,
    is_minor: person.is_minor,
    stated_village: person.stated_village ?? '',
    stated_district: person.stated_district ?? '',
    clothing: person.clothing ?? '',
    marks: person.marks ?? '',
    notes: person.notes ?? '',
  };
}
