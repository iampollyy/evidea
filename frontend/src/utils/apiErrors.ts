import type { FormErrors } from '@/shared/types/forms.types';
import { ApiError } from './http';

export function isSessionExpired(error: unknown) {
  return error instanceof ApiError && error.status === 401;
}

export function getFieldErrors<T>(error: unknown, prefix = ''): FormErrors<T> {
  if (!(error instanceof ApiError)) return {};
  const scope = prefix ? `${prefix}.` : '';
  return Object.entries(error.fieldErrors).reduce<FormErrors<T>>((errors, [path, message]) => {
    if (!path.startsWith(scope)) return errors;
    const field = path.slice(scope.length);
    if (!field || field.includes('.')) return errors;
    return { ...errors, [field]: message };
  }, {});
}
