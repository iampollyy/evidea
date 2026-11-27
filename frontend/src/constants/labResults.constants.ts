import type { LabResultStatus } from '@/shared/types/labResults.types';
import type { BadgeVariant } from '@/shared/ui/atoms/Badge/Badge';

export const LAB_RESULT_STATUSES: Record<
  LabResultStatus,
  { label: string; variant: BadgeVariant }
> = {
  completed: { label: 'Completed', variant: 'success' },
  pending: { label: 'Pending', variant: 'warning' },
  notAvailable: { label: 'Not Available', variant: 'neutral' },
};

export const LAB_RESULT_COLUMNS = [
  'Test / Investigation',
  'Category',
  'Date',
  'Status',
  'Result summary',
] as const;

export const LAB_RESULT_NOT_SCHEDULED = 'Not scheduled';

export const LAB_REPORT_CATEGORY = 'Laboratory Test';

export const LAB_REPORT_SUMMARY_SIZE = 3;

export const LAB_REPORTS_SOURCE_NOTE =
  'Imported from the laboratory system. Every report listed here is attached to a new clinical case, so the analysis can follow trends over time.';
