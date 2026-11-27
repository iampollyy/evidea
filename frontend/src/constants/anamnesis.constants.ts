import type { AnamnesisValues } from '@/shared/types/cases.types';

export const ANAMNESIS_NOTES_HINT =
  'Clinical notes support unrestricted natural-language entry. No symptom codes are required.';

export const ANAMNESIS_FIELDS: { id: keyof AnamnesisValues; label: string }[] = [
  { id: 'chiefComplaint', label: 'Chief Complaint' },
  { id: 'symptomsDuration', label: 'History of Present Illness' },
  { id: 'pastMedicalHistory', label: 'Past Medical History' },
  { id: 'familyHistory', label: 'Family History' },
  { id: 'medications', label: 'Medication History' },
  { id: 'allergies', label: 'Allergies' },
];

export const CHIEF_COMPLAINT_MIN_LENGTH = 10;

export const CHIEF_COMPLAINT_ERROR = `Chief complaint must be at least ${CHIEF_COMPLAINT_MIN_LENGTH} characters.`;

export const STABLE_ANAMNESIS_FIELDS: (keyof AnamnesisValues)[] = [
  'pastMedicalHistory',
  'familyHistory',
  'medications',
  'allergies',
];

export const ANAMNESIS_SAVED_NOTICE = 'Anamnesis saved.';

export const ANAMNESIS_EMPTY_NOTE =
  'This patient has no clinical case yet. Create a case to record the anamnesis.';
