import { Navigate, useLocation } from 'react-router-dom';

import type { ProtectedRouteProps } from '@/shared/types/routes.types';
import { SessionExpiredDialog } from '@/shared/ui/components/SessionExpiredDialog/SessionExpiredDialog';
import { useAppDispatch, useAppSelector } from '@/store/hooks';
import { checkSession, selectSessionState, userCleared } from '@/store/sessionSlice';
import { ROUTES } from './paths';

export function ProtectedRoute({ children, requiredRole }: ProtectedRouteProps) {
  const sessionState = useAppSelector(selectSessionState);
  const dispatch = useAppDispatch();
  const location = useLocation();

  if (sessionState === 'checking') {
    return <p role="status">Checking your session…</p>;
  }

  if (sessionState === 'signedOut') {
    return <Navigate to={ROUTES.login} replace />;
  }

  if (sessionState === 'unauthenticated') {
    return <Navigate to={ROUTES.login} state={{ from: location }} replace />;
  }

  if ('user' in sessionState || 'expiredUser' in sessionState) {
    const user = 'user' in sessionState ? sessionState.user : sessionState.expiredUser;
    if (requiredRole && user.role !== requiredRole) {
      return <Navigate to={ROUTES.forbidden} replace />;
    }

    return (
      <>
        {children}
        {'expiredUser' in sessionState && (
          <SessionExpiredDialog onSignIn={() => dispatch(userCleared())} />
        )}
      </>
    );
  }

  return (
    <main>
      <p role="alert">Unable to verify your session: {sessionState.error}</p>
      <button type="button" onClick={() => dispatch(checkSession())}>
        Try again
      </button>
    </main>
  );
}
