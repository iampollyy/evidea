import type { CaseSummary } from '@/shared/types/cases.types';
import type { ClinicalCaseOption, ClinicalCaseStatus } from '@/shared/types/clinicalCases.types';
import type { RunStatus } from '@/shared/types/predictions.types';
import { toIsoDate } from '@/utils/date';
import { toPatientCode } from './patient';

const CASE_STATUS_BY_RUN: Record<RunStatus, ClinicalCaseStatus> = {
  pending: 'inProgress',
  processing: 'inProgress',
  completed: 'analyzed',
  failed: 'failed',
  unsupported: 'failed',
};

export function toCaseCode(caseId: string) {
  return `CASE-${caseId.slice(0, 6).toUpperCase()}`;
}

export function toClinicalCaseOption(summary: CaseSummary): ClinicalCaseOption {
  return {
    id: summary.id,
    patientCode: toPatientCode(summary.patientId),
    caseCode: toCaseCode(summary.id),
    updatedAt: toIsoDate(new Date(summary.updatedAt)),
    hasHistory: summary.chiefComplaint.length > 0,
    labTestsCount: summary.labReportCount,
    status: summary.latestRunStatus ? CASE_STATUS_BY_RUN[summary.latestRunStatus] : 'notAnalyzed',
  };
}
