import { CHIEF_COMPLAINT_ERROR, CHIEF_COMPLAINT_MIN_LENGTH } from '@/constants/anamnesis.constants';
import type { AnamnesisValues } from '@/shared/types/cases.types';
import type { FormErrors } from '@/shared/types/forms.types';

export function validateAnamnesis({
  chiefComplaint,
}: AnamnesisValues): FormErrors<AnamnesisValues> {
  return (chiefComplaint?.length ?? 0) < CHIEF_COMPLAINT_MIN_LENGTH
    ? { chiefComplaint: CHIEF_COMPLAINT_ERROR }
    : {};
}
