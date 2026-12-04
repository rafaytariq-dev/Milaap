import type { StatusTone } from '../../components/ui';
import type { FoundStatus, Sex } from './types';

export const STATUS_LABELS: Record<FoundStatus, string> = {
  in_care: 'In care',
  reunited: 'Reunited',
  transferred: 'Transferred',
};

export const STATUS_TONES: Record<FoundStatus, StatusTone> = {
  in_care: 'info',
  reunited: 'ok',
  transferred: 'neutral',
};

export const SEX_LABELS: Record<Sex, string> = {
  male: 'Male',
  female: 'Female',
  unknown: 'Not known',
};

export function formatAge(age: number | null, estimated: boolean): string {
  if (age === null) return 'Not known';
  return estimated ? `About ${age}` : String(age);
}

const dateFormat = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' });
const dateTimeFormat = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
});

export function formatDate(iso: string): string {
  return dateFormat.format(new Date(iso));
}

export function formatDateTime(iso: string): string {
  return dateTimeFormat.format(new Date(iso));
}
