import type { CurrentUser } from './auth.types';

export type SessionState =
  | 'checking'
  | { user: CurrentUser }
  | { expiredUser: CurrentUser }
  | 'unauthenticated'
  | 'signedOut'
  | { error: string };

export type CurrentUserPatch = Partial<Omit<CurrentUser, 'id'>>;
