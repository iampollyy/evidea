import type { ClinicalCaseStatus } from '@/shared/types/clinicalCases.types';
import type { BadgeVariant } from '@/shared/ui/atoms/Badge/Badge';

export const CLINICAL_CASE_STATUSES: Record<
  ClinicalCaseStatus,
  { label: string; variant: BadgeVariant }
> = {
  analyzed: { label: 'Analyzed', variant: 'success' },
  inProgress: { label: 'In progress', variant: 'info' },
  failed: { label: 'Failed', variant: 'error' },
  notAnalyzed: { label: 'Not analyzed', variant: 'neutral' },
};

export const CLINICAL_CASE_COLUMNS = [
  'Patient ID',
  'Case ID',
  'Last Updated',
  'Clinical Data',
  'Status',
] as const;
