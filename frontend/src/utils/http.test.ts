import { afterEach, describe, expect, it, vi } from 'vitest';

import { SESSION_EXPIRED_MESSAGE } from '@/constants/session.constants';
import { getFieldErrors, isSessionExpired } from './apiErrors';
import { ApiError, getJson, sendJson, setUnauthorizedHandler, toApiError } from './http';

function problem(status: number, body: Record<string, unknown> = {}) {
  return new Response(JSON.stringify({ status, ...body }), {
    status,
    headers: { 'Content-Type': 'application/problem+json' },
  });
}

describe('toApiError', () => {
  afterEach(() => setUnauthorizedHandler(null));

  it('reports an expired session and notifies the unauthorized handler', async () => {
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);

    const error = await toApiError(problem(401, { code: 'UNAUTHENTICATED' }), 'Unable to load');

    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe(SESSION_EXPIRED_MESSAGE);
    expect(isSessionExpired(error)).toBe(true);
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it('collects field errors from a validation problem', async () => {
    const error = await toApiError(
      problem(422, {
        code: 'VALIDATION_ERROR',
        errors: [
          { field: 'email', message: 'Invalid email' },
          { field: 'anamnesis.chiefComplaint', message: 'Too short' },
          { field: 'email', message: 'Second message is ignored' },
        ],
      }),
      'Unable to save patient',
    );

    expect(error.message).toBe('Unable to save patient: check the highlighted fields.');
    expect(error.fieldErrors).toEqual({
      email: 'Invalid email',
      'anamnesis.chiefComplaint': 'Too short',
    });
    expect(getFieldErrors(error)).toEqual({ email: 'Invalid email' });
    expect(getFieldErrors(error, 'anamnesis')).toEqual({ chiefComplaint: 'Too short' });
  });

  it('prefers a known message for the problem code', async () => {
    const error = await toApiError(problem(409, { code: 'EMAIL_ALREADY_USED' }), 'Unable to add', {
      EMAIL_ALREADY_USED: 'Email is taken.',
    });

    expect(error.message).toBe('Email is taken.');
    expect(error.code).toBe('EMAIL_ALREADY_USED');
  });

  it('falls back to the status for bodies that are not JSON', async () => {
    const error = await toApiError(new Response('oops', { status: 503 }), 'Unable to load');

    expect(error.message).toBe('Unable to load: HTTP 503');
    expect(error.fieldErrors).toEqual({});
  });
});

describe('request helpers', () => {
  it('throws an ApiError for failed reads and writes', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValueOnce(problem(404)).mockResolvedValueOnce(problem(422)),
    );

    await expect(getJson('/api/x', 'Unable to load')).rejects.toThrow('Unable to load: not found.');
    await expect(sendJson('/api/x', 'POST', 'Unable to save', {})).rejects.toThrow(
      'Unable to save: some fields are invalid.',
    );
  });

  it('ignores non-API errors when reading field errors', () => {
    expect(getFieldErrors(new Error('boom'))).toEqual({});
    expect(isSessionExpired(new Error('boom'))).toBe(false);
  });
});
