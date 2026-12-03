import type { SessionState } from '@/shared/types/session.types';

export const INITIAL_SESSION_STATE: SessionState = 'checking';

export const UNKNOWN_SESSION_ERROR = 'Unknown session check error';

export const SESSION_EXPIRED_MESSAGE = 'Your session has expired. Sign in again to continue.';

export const SESSION_EXPIRED_COPY = {
  title: 'Your session has expired',
  text: 'For security, you were signed out. Sign in again to continue — you will return to this page.',
};
