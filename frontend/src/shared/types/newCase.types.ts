import type { NEW_CASE_STEPS } from '@/constants/newCase.constants';
import type { PatientBannerPatient } from '@/shared/ui/components/PatientBanner/PatientBanner';
import type { AnamnesisValues, LabReport, VitalSignsValues } from './cases.types';
import type { FormErrors } from './forms.types';
import type { LabResult } from './labResults.types';
import type { PatientDetail } from './patients.types';

export type NewCaseStep = (typeof NEW_CASE_STEPS)[number]['id'];

export interface NewCaseData {
  patient: PatientBannerPatient | null;
  step: NewCaseStep;
  vitals: VitalSignsValues | null;
  anamnesis: AnamnesisValues | null;
  anamnesisErrors: FormErrors<AnamnesisValues>;
  vitalsErrors: FormErrors<VitalSignsValues>;
  labResults: LabResult[];
  labError: string | null;
  isSubmitting: boolean;
  submitError: string | null;
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
  onVitalsSave: (values: VitalSignsValues) => void;
  onAnamnesisSave: (values: AnamnesisValues) => void;
  onBack: () => void;
  onSubmit: () => void;
}

export interface NewCasePageProps {
  patientId: string;
  onCancel: () => void;
  onCreated: (caseId: string) => void;
}

export interface LoadedNewCase {
  key: number;
  patient: PatientDetail | null;
  previousAnamnesis: AnamnesisValues | null;
  labReports: LabReport[];
  error: string | null;
  labError: string | null;
}
