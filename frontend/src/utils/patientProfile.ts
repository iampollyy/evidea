import { PATIENT_PROFILE_TABS } from '@/constants/patientProfile.constants';
import type { VitalSignsRecord } from '@/shared/types/cases.types';
import type { PatientProfileTab } from '@/shared/types/patientProfile.types';

export function isPatientProfileTab(value: unknown): value is PatientProfileTab {
  return PATIENT_PROFILE_TABS.some((tab) => tab.id === value);
}

export function getLatestVitalSigns(records: VitalSignsRecord[]) {
  return records.reduce<VitalSignsRecord | null>(
    (latest, record) => (!latest || record.createdAt > latest.createdAt ? record : latest),
    null,
  );
}
