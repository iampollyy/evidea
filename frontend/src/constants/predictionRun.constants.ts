import type { RunStatus } from '@/shared/types/predictions.types';

export const RUN_STATUSES = [
  'pending',
  'processing',
  'completed',
  'failed',
  'unsupported',
] as const satisfies readonly RunStatus[];
