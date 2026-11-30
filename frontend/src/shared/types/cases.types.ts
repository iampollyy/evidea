import type { RunStatus } from './predictions.types';

export interface VitalSignsValues {
  weightKg: number | null;
  systolicBpMmhg: number | null;
  diastolicBpMmhg: number | null;
  heartRateBpm: number | null;
  respiratoryRate: number | null;
  bodyTempCelsius: number | null;
  spo2Percent: number | null;
}

export interface VitalSignsRecord extends VitalSignsValues {
  id: string;
  createdAt: string;
}

export interface AnamnesisValues {
  chiefComplaint: string | null;
  symptomsDuration: string | null;
  clinicalNotes: string | null;
  familyHistory: string | null;
  medications: string | null;
  pastMedicalHistory: string | null;
  allergies: string | null;
}

export type AnamnesisFormValues = Record<keyof AnamnesisValues, string>;

export type LabValue = boolean | number | string;

export interface LabAnalyte {
  id: string;
  code: string;
  name: string;
  unit: string | null;
}

export interface LabReportResult {
  id: string;
  analyte: LabAnalyte;
  value: LabValue;
}

export interface LabReport {
  id: string;
  panelName: string;
  collectedAt: string;
  results: LabReportResult[];
}

export interface CaseSummary {
  id: string;
  patientId: string;
  createdAt: string;
  updatedAt: string;
  chiefComplaint: string;
  labReportCount: number;
  latestRunStatus: RunStatus | null;
}

export interface CaseCreateInput {
  anamnesis: AnamnesisValues;
  vitalSigns: VitalSignsValues | null;
}
