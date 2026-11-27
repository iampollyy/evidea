import { LAB_REPORT_CATEGORY, LAB_REPORT_SUMMARY_SIZE } from '@/constants/labResults.constants';
import type { LabReport, LabReportResult, LabValue } from '@/shared/types/cases.types';
import type { LabResult } from '@/shared/types/labResults.types';
import { toIsoDate } from '@/utils/date';

export function formatLabValue(value: LabValue | null, unit: string | null) {
  if (value === null) return '—';
  if (typeof value === 'boolean') return value ? 'positive' : 'negative';
  return unit ? `${value} ${unit}` : String(value);
}

function formatResult({ analyte, value }: LabReportResult) {
  return `${analyte.code} ${formatLabValue(value, analyte.unit)}`;
}

export function toLabResult({ id, panelName, collectedAt, results }: LabReport): LabResult {
  return {
    id,
    name: panelName,
    category: LAB_REPORT_CATEGORY,
    date: toIsoDate(new Date(collectedAt)),
    status: 'completed',
    summary: results.slice(0, LAB_REPORT_SUMMARY_SIZE).map(formatResult).join(' · '),
    details: results
      .map(({ analyte, value }) => `${analyte.name}: ${formatLabValue(value, analyte.unit)}`)
      .join('; '),
  };
}
