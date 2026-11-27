import { VITAL_FIELD_ORDER } from '@/constants/vitalSigns.constants';
import { RUN_STATUSES } from '@/constants/predictionRun.constants';
import type { CaseDetail, CaseLabReport } from '@/shared/types/caseReview.types';
import type {
  AnamnesisValues,
  CaseCreateInput,
  CaseSummary,
  LabReport,
  LabReportResult,
  VitalSignsRecord,
} from '@/shared/types/cases.types';
import { getJson, readErrorCode, sendJson } from '@/utils/http';
import { isNullableString, isOneOf, isRecord } from '@/utils/typeGuards';

const API_URL = '/api/v1';
const CASES_PAGE_SIZE = '100';

const ANAMNESIS_KEYS: (keyof AnamnesisValues)[] = [
  'chiefComplaint',
  'symptomsDuration',
  'clinicalNotes',
  'familyHistory',
  'medications',
  'pastMedicalHistory',
  'allergies',
];

const CASE_CONFLICTS: Record<string, string> = {
  PATIENT_ARCHIVED: 'Archived patients cannot get new clinical data.',
};

function patientUrl(patientId: string, path: string) {
  return `${API_URL}/patients/${encodeURIComponent(patientId)}/${path}`;
}

function caseUrl(caseId: string, path = '') {
  return `${API_URL}/cases/${encodeURIComponent(caseId)}${path}`;
}

async function throwCaseError(response: Response, action: string): Promise<never> {
  if (response.status === 409) {
    const code = await readErrorCode(response);
    throw new Error((code && CASE_CONFLICTS[code]) ?? `${action}: conflict with existing data.`);
  }
  if (response.status === 422) {
    throw new Error(`${action}: some fields are invalid.`);
  }
  throw new Error(`${action}: HTTP ${response.status}`);
}

function isVitalSignsRecord(value: unknown): value is VitalSignsRecord {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.createdAt === 'string' &&
    VITAL_FIELD_ORDER.every((field) => typeof value[field] === 'number' || value[field] === null)
  );
}

function isAnamnesis(value: unknown): value is AnamnesisValues {
  return isRecord(value) && ANAMNESIS_KEYS.every((key) => isNullableString(value[key]));
}

function toAnamnesis(value: AnamnesisValues): AnamnesisValues {
  return {
    chiefComplaint: value.chiefComplaint,
    symptomsDuration: value.symptomsDuration,
    clinicalNotes: value.clinicalNotes,
    familyHistory: value.familyHistory,
    medications: value.medications,
    pastMedicalHistory: value.pastMedicalHistory,
    allergies: value.allergies,
  };
}

function toCaseLabReport(value: unknown): CaseLabReport | null {
  if (!isRecord(value) || typeof value.id !== 'string' || !isRecord(value.panel)) return null;
  const { name } = value.panel;
  return typeof name === 'string' ? { id: value.id, panelName: name } : null;
}

function toLabResult(value: unknown): LabReportResult | null {
  if (!isRecord(value) || typeof value.id !== 'string' || !isRecord(value.analyte)) return null;
  const { analyte } = value;
  const isValue = ['boolean', 'number', 'string'].includes(typeof value.value);
  if (
    !isValue ||
    typeof analyte.id !== 'string' ||
    typeof analyte.code !== 'string' ||
    typeof analyte.name !== 'string' ||
    !isNullableString(analyte.unit)
  ) {
    return null;
  }
  return {
    id: value.id,
    analyte: { id: analyte.id, code: analyte.code, name: analyte.name, unit: analyte.unit },
    value: value.value as LabReportResult['value'],
  };
}

function toLabReport(value: unknown): LabReport | null {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.collectedAt !== 'string' ||
    !isRecord(value.panel) ||
    typeof value.panel.name !== 'string' ||
    !Array.isArray(value.results)
  ) {
    return null;
  }
  return {
    id: value.id,
    panelName: value.panel.name,
    collectedAt: value.collectedAt,
    results: value.results
      .map(toLabResult)
      .filter((result): result is LabReportResult => result !== null),
  };
}

function toCaseSummary(value: unknown): CaseSummary | null {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.patientId !== 'string' ||
    typeof value.createdAt !== 'string' ||
    typeof value.updatedAt !== 'string' ||
    typeof value.chiefComplaint !== 'string' ||
    typeof value.labReportCount !== 'number' ||
    !(value.latestRunStatus === null || isOneOf(RUN_STATUSES, value.latestRunStatus))
  ) {
    return null;
  }
  return {
    id: value.id,
    patientId: value.patientId,
    createdAt: value.createdAt,
    updatedAt: value.updatedAt,
    chiefComplaint: value.chiefComplaint,
    labReportCount: value.labReportCount,
    latestRunStatus: value.latestRunStatus,
  };
}

function toCaseDetail(detail: unknown, action: string): CaseDetail {
  if (
    !isRecord(detail) ||
    typeof detail.id !== 'string' ||
    typeof detail.patientId !== 'string' ||
    !isAnamnesis(detail.anamnesis) ||
    !Array.isArray(detail.vitalSigns) ||
    !Array.isArray(detail.labReports)
  ) {
    throw new Error(`${action}: invalid response`);
  }

  return {
    id: detail.id,
    patientId: detail.patientId,
    anamnesis: toAnamnesis(detail.anamnesis),
    vitalSigns: detail.vitalSigns.filter(isVitalSignsRecord),
    labReports: detail.labReports
      .map(toCaseLabReport)
      .filter((report): report is CaseLabReport => report !== null),
  };
}

export async function listPatientCases(
  patientId: string,
  signal?: AbortSignal,
): Promise<CaseSummary[]> {
  const params = new URLSearchParams({ page: '1', pageSize: CASES_PAGE_SIZE });
  const page = await getJson(
    `${patientUrl(patientId, 'cases')}?${params.toString()}`,
    'Unable to load clinical cases',
    signal,
  );
  if (!isRecord(page) || !Array.isArray(page.items)) {
    throw new Error('Unable to load clinical cases: invalid response');
  }
  return page.items.map(toCaseSummary).filter((item): item is CaseSummary => item !== null);
}

export async function listPatientLabReports(
  patientId: string,
  signal?: AbortSignal,
): Promise<LabReport[]> {
  const body = await getJson(
    patientUrl(patientId, 'lab-reports'),
    'Unable to load laboratory results',
    signal,
  );
  if (!isRecord(body) || !Array.isArray(body.items)) {
    throw new Error('Unable to load laboratory results: invalid response');
  }
  return body.items.map(toLabReport).filter((report): report is LabReport => report !== null);
}

export async function getCase(caseId: string, signal?: AbortSignal): Promise<CaseDetail> {
  const action = 'Unable to load clinical case';
  return toCaseDetail(await getJson(caseUrl(caseId), action, signal), action);
}

export async function createCase(
  patientId: string,
  { anamnesis, vitalSigns }: CaseCreateInput,
  signal?: AbortSignal,
): Promise<CaseDetail> {
  const action = 'Unable to create clinical case';
  const response = await sendJson(
    patientUrl(patientId, 'cases'),
    'POST',
    { anamnesis, vitalSigns, labReports: [] },
    signal,
  );
  if (!response.ok) return throwCaseError(response, action);
  return toCaseDetail(await response.json(), action);
}

export async function replaceAnamnesis(
  caseId: string,
  anamnesis: AnamnesisValues,
  signal?: AbortSignal,
): Promise<AnamnesisValues> {
  const action = 'Unable to save anamnesis';
  const response = await sendJson(caseUrl(caseId, '/anamnesis'), 'PUT', anamnesis, signal);
  if (!response.ok) return throwCaseError(response, action);
  const body: unknown = await response.json();
  if (!isAnamnesis(body)) {
    throw new Error(`${action}: invalid response`);
  }
  return toAnamnesis(body);
}
