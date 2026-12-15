import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { logout } from '@/api/auth';
import { ROUTES } from '@/routes/paths';
import { useAppDispatch } from '@/store/hooks';
import { userSignedOut } from '@/store/sessionSlice';

export function useSignOut() {
  const navigate = useNavigate();
  const dispatch = useAppDispatch();
  const [signOutError, setSignOutError] = useState<string | null>(null);

  const signOut = async () => {
    setSignOutError(null);
    try {
      await logout();
      dispatch(userSignedOut());
      navigate(ROUTES.login, { replace: true });
    } catch (error) {
      setSignOutError(error instanceof Error ? error.message : 'Unable to sign out');
    }
  };

  return { signOutError, signOut };
}
