import type { LabOrderStatus } from '@/shared/types/labOrders.types';

export const LAB_ORDER_STATUSES = [
  'pending',
  'processing',
  'completed',
  'failed',
] as const satisfies readonly LabOrderStatus[];

export const OPEN_LAB_ORDER_STATUSES: readonly LabOrderStatus[] = ['pending', 'processing'];

export const LAB_ORDER_ERRORS: Record<string, string> = {
  LAB_ORDER_IN_PROGRESS: 'A lab order for this patient is already in progress.',
  PATIENT_ARCHIVED: 'Archived patients cannot get new lab orders.',
  NO_LAB_PANELS: 'The laboratory catalog is empty. Ask an administrator to load it.',
};

export const LAB_ORDER_PENDING_SUMMARY: Record<'pending' | 'processing', string> = {
  pending: 'Ordered · waiting for the laboratory',
  processing: 'Samples are being analysed',
};

export const LAB_ORDER_STATUS_COPY = {
  open: 'Lab order in progress. Results appear here as soon as the laboratory returns them.',
  completed: 'Results received from the laboratory.',
  failed: 'The laboratory could not complete the order.',
};

export const LAB_ORDER_BUTTON_COPY = {
  idle: 'Order Lab Tests',
  submitting: 'Ordering…',
};

export const LAB_ORDER_POLL_MS = 2000;
