import { CHIEF_COMPLAINT_ERROR, CHIEF_COMPLAINT_MIN_LENGTH } from '@/constants/anamnesis.constants';
import type { AnamnesisValues } from '@/shared/types/cases.types';

export function validateAnamnesis({ chiefComplaint }: AnamnesisValues): string | null {
  return (chiefComplaint?.length ?? 0) < CHIEF_COMPLAINT_MIN_LENGTH ? CHIEF_COMPLAINT_ERROR : null;
}
