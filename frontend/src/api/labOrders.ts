import {
  LAB_ORDER_ERRORS,
  LAB_ORDER_POLL_MS,
  LAB_ORDER_STATUSES,
} from '@/constants/labOrders.constants';
import type { LabOrder, LabOrderPanel, LabOrderPoll } from '@/shared/types/labOrders.types';
import { getJson, request, sendJson } from '@/utils/http';
import { isNullableString, isOneOf, isRecord } from '@/utils/typeGuards';

const API_URL = '/api/v1';

function orderUrl(orderId: string) {
  return `${API_URL}/lab-orders/${encodeURIComponent(orderId)}`;
}

function patientOrdersUrl(patientId: string) {
  return `${API_URL}/patients/${encodeURIComponent(patientId)}/lab-orders`;
}

function retryAfterMs(response: Response) {
  const seconds = Number(response.headers.get('Retry-After'));
  return seconds > 0 ? seconds * 1000 : LAB_ORDER_POLL_MS;
}

function toPanels(values: unknown[]): LabOrderPanel[] {
  return values.flatMap((value) =>
    isRecord(value) && typeof value.code === 'string' && typeof value.name === 'string'
      ? [{ code: value.code, name: value.name }]
      : [],
  );
}

function toLabOrder(value: unknown, action: string): LabOrder {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    !isOneOf(LAB_ORDER_STATUSES, value.status) ||
    !Array.isArray(value.panels) ||
    typeof value.reportCount !== 'number' ||
    typeof value.createdAt !== 'string' ||
    !isNullableString(value.errorMessage)
  ) {
    throw new Error(`${action}: invalid response`);
  }
  return {
    id: value.id,
    status: value.status,
    panels: toPanels(value.panels),
    reportCount: value.reportCount,
    createdAt: value.createdAt,
    errorMessage: value.errorMessage,
  };
}

export async function listPatientLabOrders(
  patientId: string,
  signal?: AbortSignal,
): Promise<LabOrder[]> {
  const action = 'Unable to load lab orders';
  const body = await getJson(patientOrdersUrl(patientId), action, signal);
  if (!isRecord(body) || !Array.isArray(body.items)) {
    throw new Error(`${action}: invalid response`);
  }
  return body.items.map((item) => toLabOrder(item, action));
}

export async function createLabOrder(
  patientId: string,
  signal?: AbortSignal,
): Promise<LabOrderPoll> {
  const action = 'Unable to order lab tests';
  const response = await sendJson(
    patientOrdersUrl(patientId),
    'POST',
    action,
    undefined,
    signal,
    LAB_ORDER_ERRORS,
  );
  return { order: toLabOrder(await response.json(), action), retryAfterMs: retryAfterMs(response) };
}

export async function getLabOrder(orderId: string, signal?: AbortSignal): Promise<LabOrderPoll> {
  const action = 'Unable to load lab order';
  const response = await request(orderUrl(orderId), action, { signal });
  return { order: toLabOrder(await response.json(), action), retryAfterMs: retryAfterMs(response) };
}
