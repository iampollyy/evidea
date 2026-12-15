import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { getCurrentUser, login, logout } from '@/api/auth';
import { useSignOut } from '@/shared/hooks/useSignOut';
import type { UserRole } from '@/shared/types/auth.types';
import { createUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/render';
import { ROUTES } from './paths';
import { ProtectedRoute } from './ProtectedRoute';
import { ForbiddenRoute, LoginRoute } from './RoutePages';

vi.mock('@/api/auth', () => ({
  getCurrentUser: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
}));

const getCurrentUserMock = vi.mocked(getCurrentUser);
const loginMock = vi.mocked(login);
const logoutMock = vi.mocked(logout);

function WorkspacePage({ title }: { title: string }) {
  const { signOut } = useSignOut();

  return (
    <>
      <h1>{title}</h1>
      <button type="button" onClick={signOut}>
        Sign out
      </button>
    </>
  );
}

function guarded(role: UserRole, title: string) {
  return (
    <ProtectedRoute requiredRole={role}>
      <WorkspacePage title={title} />
    </ProtectedRoute>
  );
}

function renderApp(route: string) {
  return renderWithProviders(
    <Routes>
      <Route path={ROUTES.login} element={<LoginRoute />} />
      <Route path={ROUTES.forbidden} element={<ForbiddenRoute />} />
      <Route path={ROUTES.admin.root} element={guarded('admin', 'Admin home')} />
      <Route path={ROUTES.admin.doctors} element={guarded('admin', 'Doctors list')} />
      <Route path={ROUTES.doctor.root} element={guarded('clinician', 'Doctor home')} />
      <Route path={ROUTES.doctor.patientTab} element={guarded('clinician', 'Patient profile')} />
    </Routes>,
    { route },
  );
}

async function signIn(user: ReturnType<typeof renderApp>['user']) {
  await user.type(await screen.findByLabelText('Email Address'), 'someone@clinic.example');
  await user.type(screen.getByLabelText('Password'), 'correct-password');
  await user.click(screen.getByRole('button', { name: 'Login' }));
}

describe('sign-in redirect', () => {
  beforeEach(() => {
    getCurrentUserMock.mockReset();
    loginMock.mockReset();
    logoutMock.mockReset().mockResolvedValue(undefined);
  });

  it('opens the clinician home after an admin signs out and a clinician signs in', async () => {
    getCurrentUserMock.mockResolvedValue(createUser({ role: 'admin' }));
    loginMock.mockResolvedValue(createUser({ id: 'user-2', role: 'clinician' }));
    const { user } = renderApp(ROUTES.admin.doctors);

    await user.click(await screen.findByRole('button', { name: 'Sign out' }));
    await signIn(user);

    expect(await screen.findByRole('heading', { name: 'Doctor home' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Access denied' })).not.toBeInTheDocument();
  });

  it('does not return to the previous page after a deliberate sign-out', async () => {
    getCurrentUserMock.mockResolvedValue(createUser({ role: 'clinician' }));
    loginMock.mockResolvedValue(createUser({ id: 'user-2', role: 'clinician' }));
    const { user } = renderApp('/doctor/patients/patient-1/overview');

    await user.click(await screen.findByRole('button', { name: 'Sign out' }));
    await signIn(user);

    expect(await screen.findByRole('heading', { name: 'Doctor home' })).toBeInTheDocument();
  });

  it('returns to the requested page when it belongs to the signed-in role', async () => {
    getCurrentUserMock.mockResolvedValue(null);
    loginMock.mockResolvedValue(createUser({ role: 'clinician' }));
    const { user } = renderApp('/doctor/patients/patient-1/overview');

    await signIn(user);

    expect(await screen.findByRole('heading', { name: 'Patient profile' })).toBeInTheDocument();
  });

  it('ignores a requested page of another role and opens the home of the signed-in role', async () => {
    getCurrentUserMock.mockResolvedValue(null);
    loginMock.mockResolvedValue(createUser({ role: 'admin' }));
    const { user } = renderApp('/doctor/patients/patient-1/overview');

    await signIn(user);

    expect(await screen.findByRole('heading', { name: 'Admin home' })).toBeInTheDocument();
  });
});
