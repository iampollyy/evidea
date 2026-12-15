import type { NewCaseStep } from '@/shared/types/newCase.types';

export const NEW_CASE_STEPS = [
  { id: 'vitals', label: 'Vital signs' },
  { id: 'anamnesis', label: 'Anamnesis' },
  { id: 'laboratory', label: 'Laboratory data' },
] as const;

export const FIRST_NEW_CASE_STEP: NewCaseStep = 'vitals';

export const NEW_CASE_COPY = {
  title: 'New Clinical Case',
  subtitle:
    'Record today’s measurements and anamnesis. Laboratory results are attached automatically.',
  labTitle: 'Laboratory data for this case',
  labNote:
    'All laboratory reports on record are attached to the case with their collection dates, so the analysis can follow trends over time.',
  noLabsNote:
    'No laboratory results on record yet. To include them, order lab tests on the patient’s Laboratory Tests tab before creating the case.',
};
