import { PATIENT_STATUSES } from '@/constants/patient.constants';
import { SEXES } from '@/constants/person.constants';
import type {
  ListPatientsOptions,
  PatientCreateInput,
  PatientDetail,
  PatientListItem,
  PatientReplaceInput,
  PatientsPage,
} from '@/shared/types/patients.types';
import { getJson, request, sendJson } from '@/utils/http';
import { isNullableString, isOneOf, isRecord } from '@/utils/typeGuards';

const PATIENTS_URL = '/api/v1/patients';

const PATIENT_CONFLICTS: Record<string, string> = {
  EMAIL_ALREADY_USED: 'Another active patient already uses this email.',
  PATIENT_ARCHIVED: 'Archived patients cannot be changed.',
};

function isPatientListItem(value: unknown): value is PatientListItem {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.name === 'string' &&
    typeof value.surname === 'string' &&
    typeof value.age === 'number' &&
    isOneOf(SEXES, value.sex) &&
    isOneOf(PATIENT_STATUSES, value.status) &&
    isNullableString(value.photoUrl) &&
    isNullableString(value.lastVisitAt)
  );
}

function isPatientDetail(value: unknown): value is PatientDetail {
  return (
    isPatientListItem(value) &&
    isRecord(value) &&
    typeof value.birthDate === 'string' &&
    typeof value.email === 'string' &&
    isNullableString(value.phoneNumber) &&
    typeof value.createdOn === 'string' &&
    isNullableString(value.archivedAt)
  );
}

function patientUrl(patientId: string) {
  return `${PATIENTS_URL}/${encodeURIComponent(patientId)}`;
}

function isPatientsPage(value: unknown): value is PatientsPage {
  return (
    isRecord(value) &&
    Array.isArray(value.items) &&
    value.items.every(isPatientListItem) &&
    isRecord(value.meta) &&
    typeof value.meta.page === 'number' &&
    typeof value.meta.pageSize === 'number' &&
    typeof value.meta.totalItems === 'number' &&
    typeof value.meta.totalPages === 'number'
  );
}

export async function listPatients({
  page = 1,
  pageSize = 20,
  search,
  status,
  sort,
  signal,
}: ListPatientsOptions = {}): Promise<PatientsPage> {
  const params = new URLSearchParams({ page: String(page), pageSize: String(pageSize) });
  Object.entries({ search, status, sort }).forEach(([key, value]) => {
    if (value) params.set(key, value);
  });

  const pageData = await getJson(
    `${PATIENTS_URL}?${params.toString()}`,
    'Unable to load patients',
    signal,
  );
  if (!isPatientsPage(pageData)) {
    throw new Error('Unable to load patients: invalid response');
  }

  return pageData;
}

export async function createPatient(
  input: PatientCreateInput,
  signal?: AbortSignal,
): Promise<void> {
  await sendJson(PATIENTS_URL, 'POST', 'Unable to add patient', input, signal, PATIENT_CONFLICTS);
}

export async function getPatient(patientId: string, signal?: AbortSignal): Promise<PatientDetail> {
  const response = await request(
    patientUrl(patientId),
    'Unable to load patient',
    { signal },
    {
      NOT_FOUND: 'Patient not found.',
    },
  );

  const patient: unknown = await response.json();
  if (!isPatientDetail(patient)) {
    throw new Error('Unable to load patient: invalid response');
  }

  return patient;
}

export async function replacePatient(
  patientId: string,
  input: PatientReplaceInput,
  signal?: AbortSignal,
): Promise<PatientDetail> {
  const response = await sendJson(
    patientUrl(patientId),
    'PUT',
    'Unable to save patient',
    input,
    signal,
    PATIENT_CONFLICTS,
  );

  const patient: unknown = await response.json();
  if (!isPatientDetail(patient)) {
    throw new Error('Unable to save patient: invalid response');
  }

  return patient;
}
