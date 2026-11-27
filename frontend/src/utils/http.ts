import { isRecord } from './typeGuards';

export async function readErrorCode(response: Response): Promise<string | null> {
  try {
    const body: unknown = await response.json();
    return isRecord(body) && typeof body.code === 'string' ? body.code : null;
  } catch {
    return null;
  }
}

export async function readProblem(response: Response): Promise<Record<string, unknown>> {
  try {
    const body: unknown = await response.json();
    return isRecord(body) ? body : {};
  } catch {
    return {};
  }
}

export async function getJson(url: string, action: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(url, { credentials: 'include', signal });
  if (response.status === 404) {
    throw new Error(`${action}: not found.`);
  }
  if (!response.ok) {
    throw new Error(`${action}: HTTP ${response.status}`);
  }
  return response.json();
}

export function sendJson(
  url: string,
  method: 'POST' | 'PUT',
  body?: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  return fetch(url, {
    method,
    credentials: 'include',
    signal,
    ...(body === undefined
      ? {}
      : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  });
}
