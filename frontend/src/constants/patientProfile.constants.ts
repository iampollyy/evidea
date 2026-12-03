import type {
  AnamnesisSectionState,
  PatientProfileTab,
  ProfileSectionState,
} from '@/shared/types/patientProfile.types';

export const PATIENT_PROFILE_TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'anamnesis', label: 'Anamnesis' },
  { id: 'laboratory-tests', label: 'Laboratory Tests' },
  { id: 'diagnostics', label: 'Diagnostic Analysis' },
] as const;

export const DEFAULT_PATIENT_PROFILE_TAB: PatientProfileTab = 'overview';

export const IDLE_SECTION_STATE: ProfileSectionState = {
  isEditing: false,
  isSaving: false,
  saveError: null,
  fieldErrors: {},
};

export const IDLE_ANAMNESIS_STATE: AnamnesisSectionState = {
  isSaving: false,
  saveError: null,
  fieldErrors: {},
  notice: null,
};

export const VITALS_FROM_CASE_NOTE =
  'Vital signs are recorded when you create a new clinical case.';
