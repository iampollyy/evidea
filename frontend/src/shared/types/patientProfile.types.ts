import type { MouseEvent } from 'react';

import type { PATIENT_PROFILE_TABS } from '@/constants/patientProfile.constants';
import type { PatientBannerPatient } from '@/shared/ui/components/PatientBanner/PatientBanner';
import type { PersonalInfoFormProps } from '@/shared/ui/organisms/PersonalInfoForm/PersonalInfoForm';
import type { VitalSignsFormProps } from '@/shared/ui/organisms/VitalSignsForm/VitalSignsForm';
import type { CaseDetail } from './caseReview.types';
import type { FormErrors, PersonalInfoValues } from './forms.types';
import type { AnamnesisValues, CaseSummary, LabReport } from './cases.types';
import type { ClinicalCaseOption } from './clinicalCases.types';
import type { LabOrderSection } from './labOrders.types';
import type { LabResult } from './labResults.types';
import type { PatientDetail } from './patients.types';

export type PatientProfileTab = (typeof PATIENT_PROFILE_TABS)[number]['id'];

export interface PatientProfileNavigationProps {
  activeTab: PatientProfileTab;
  getTabHref: (tab: PatientProfileTab) => string;
  onTabNavigate?: (tab: PatientProfileTab, event: MouseEvent<HTMLAnchorElement>) => void;
  backHref: string;
  onBack?: (event: MouseEvent<HTMLAnchorElement>) => void;
  onNewCase?: () => void;
  onCaseSelect?: (caseId: string) => void;
}

export interface PatientAnamnesisSection {
  caseId: string;
  anamnesis: AnamnesisValues;
  isSaving: boolean;
  saveError: string | null;
  fieldErrors: FormErrors<AnamnesisValues>;
  notice: string | null;
  onSave: (values: AnamnesisValues) => Promise<void>;
}

export interface PatientLaboratorySection {
  results: LabResult[];
  error: string | null;
  orders: LabOrderSection;
}

export interface PatientDiagnosticsSection {
  cases: ClinicalCaseOption[];
  error: string | null;
}

export interface PatientProfileData {
  patient: PatientBannerPatient | null;
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  personalInfo: PersonalInfoFormProps | null;
  vitalSigns: VitalSignsFormProps;
  anamnesis: PatientAnamnesisSection | null;
  laboratory: PatientLaboratorySection;
  diagnostics: PatientDiagnosticsSection;
}

export type PatientProfileProps = PatientProfileNavigationProps & PatientProfileData;

export interface PatientProfilePageProps extends PatientProfileNavigationProps {
  patientId: string;
}

export interface LoadedProfile {
  key: number;
  patient: PatientDetail | null;
  error: string | null;
  cases: CaseSummary[];
  latestCase: CaseDetail | null;
  casesError: string | null;
  labReports: LabReport[];
  labError: string | null;
}

export interface ProfileSectionState {
  isEditing: boolean;
  isSaving: boolean;
  saveError: string | null;
  fieldErrors: FormErrors<PersonalInfoValues>;
}

export interface AnamnesisSectionState {
  isSaving: boolean;
  saveError: string | null;
  fieldErrors: FormErrors<AnamnesisValues>;
  notice: string | null;
}
