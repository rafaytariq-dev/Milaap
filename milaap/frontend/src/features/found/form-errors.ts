import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';
import { ApiError } from '../../api/client';

interface FieldDetail {
  field: string;
  message: string;
}

function fieldDetails(details: unknown): FieldDetail[] {
  if (!Array.isArray(details)) return [];
  return details.filter(
    (item): item is FieldDetail =>
      typeof item === 'object' &&
      item !== null &&
      typeof (item as Record<string, unknown>).field === 'string' &&
      typeof (item as Record<string, unknown>).message === 'string',
  );
}

/**
 * Put the server's `[{field, message}]` error details onto the matching form fields.
 * Returns the message to show above the form when nothing could be placed on a field.
 */
export function applyServerErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly string[],
): string | null {
  if (!(error instanceof ApiError)) return 'Something went wrong. Please try again.';
  let placed = false;
  for (const detail of fieldDetails(error.details)) {
    const top = detail.field.split('.')[0] ?? '';
    if (fields.includes(top)) {
      setError(
        detail.field as Path<T>,
        { type: 'server', message: detail.message },
        {
          shouldFocus: !placed,
        },
      );
      placed = true;
    }
  }
  return placed ? null : error.message;
}
