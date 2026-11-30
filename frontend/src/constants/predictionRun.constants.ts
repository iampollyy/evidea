import type { RunOutcome, RunStatus } from '@/shared/types/predictions.types';

export const RUN_STATUSES = [
  'pending',
  'processing',
  'completed',
  'failed',
  'unsupported',
] as const satisfies readonly RunStatus[];

export const DEFAULT_RETRY_AFTER_MS = 2000;

export const RUN_START_ERRORS: Record<string, string> = {
  PATIENT_ARCHIVED: 'Archived patients cannot be analysed.',
  NO_ACTIVE_MODEL: 'No prediction model is active. Ask an administrator to activate one.',
};

export const RUN_OUTCOME_COPY: Record<RunOutcome, { title: string; description: string }> = {
  failed: {
    title: 'Analysis failed',
    description:
      'The prediction model could not finish this run. The clinical case is saved, so you can start the analysis again.',
  },
  unsupported: {
    title: 'Case cannot be analysed',
    description:
      'The model does not support this input. Check that the anamnesis has a chief complaint, then try again.',
  },
};

export const OPEN_RUN_STATUSES: readonly RunStatus[] = ['pending', 'processing'];

export const PATIENT_NAME_FALLBACK = 'the patient';
