import { SESSION_EXPIRED_MESSAGE } from '@/constants/session.constants';
import { isRecord } from './typeGuards';

export type FieldErrors = Record<string, string>;

export type ApiErrorMessages = Partial<Record<string, string>>;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly fieldErrors: FieldErrors;

  constructor(status: number, message: string, code: string | null, fieldErrors: FieldErrors) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

export async function readErrorCode(response: Response): Promise<string | null> {
  const problem = await readProblem(response);
  return typeof problem.code === 'string' ? problem.code : null;
}

export async function readProblem(response: Response): Promise<Record<string, unknown>> {
  try {
    const body: unknown = await response.json();
    return isRecord(body) ? body : {};
  } catch {
    return {};
  }
}

function readFieldErrors(problem: Record<string, unknown>): FieldErrors {
  if (!Array.isArray(problem.errors)) return {};
  return problem.errors.reduce<FieldErrors>((errors, entry) => {
    if (isRecord(entry) && typeof entry.field === 'string' && typeof entry.message === 'string') {
      errors[entry.field] ??= entry.message;
    }
    return errors;
  }, {});
}

function describeError(
  status: number,
  action: string,
  code: string | null,
  fieldErrors: FieldErrors,
  messages: ApiErrorMessages,
) {
  const known = code ? messages[code] : undefined;
  if (known) return known;
  if (status === 401) return SESSION_EXPIRED_MESSAGE;
  if (status === 403) return `${action}: you do not have access to this action.`;
  if (status === 404) return `${action}: not found.`;
  if (status === 409) return `${action}: conflict with existing data.`;
  if (status === 422) {
    return Object.keys(fieldErrors).length > 0
      ? `${action}: check the highlighted fields.`
      : `${action}: some fields are invalid.`;
  }
  return `${action}: HTTP ${status}`;
}

export async function toApiError(
  response: Response,
  action: string,
  messages: ApiErrorMessages = {},
): Promise<ApiError> {
  const problem = await readProblem(response);
  const code = typeof problem.code === 'string' ? problem.code : null;
  const fieldErrors = response.status === 422 ? readFieldErrors(problem) : {};
  if (response.status === 401) unauthorizedHandler?.();
  return new ApiError(
    response.status,
    describeError(response.status, action, code, fieldErrors, messages),
    code,
    fieldErrors,
  );
}

export async function request(
  url: string,
  action: string,
  init: RequestInit = {},
  messages?: ApiErrorMessages,
): Promise<Response> {
  const response = await fetch(url, { credentials: 'include', ...init });
  if (!response.ok) throw await toApiError(response, action, messages);
  return response;
}

export async function getJson(
  url: string,
  action: string,
  signal?: AbortSignal,
  messages?: ApiErrorMessages,
): Promise<unknown> {
  const response = await request(url, action, { signal }, messages);
  return response.json();
}

export function sendJson(
  url: string,
  method: 'POST' | 'PUT',
  action: string,
  body?: unknown,
  signal?: AbortSignal,
  messages?: ApiErrorMessages,
): Promise<Response> {
  return request(
    url,
    action,
    {
      method,
      signal,
      ...(body === undefined
        ? {}
        : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    },
    messages,
  );
}
