import { Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';

import { DEFAULT_PATIENT_PROFILE_TAB } from '@/constants/patientProfile.constants';
import { useCurrentUser } from '@/shared/hooks/useCurrentUser';
import { CaseReviewPage } from '@/pages/CaseReviewPage/CaseReviewPage';
import { DoctorDashboardPage } from '@/pages/DoctorDashboardPage/DoctorDashboardPage';
import { ForbiddenPage } from '@/pages/ForbiddenPage/ForbiddenPage';
import { HomePage } from '@/pages/HomePage/HomePage';
import { LoginPage } from '@/pages/LoginPage/LoginPage';
import { NewCasePage } from '@/pages/NewCasePage/NewCasePage';
import { PatientProfilePage } from '@/pages/PatientProfilePage/PatientProfilePage';
import { PredictionRunPage } from '@/pages/PredictionRunPage/PredictionRunPage';
import { SetPasswordPage } from '@/pages/SetPasswordPage/SetPasswordPage';
import type { CurrentUser } from '@/shared/types/auth.types';
import type { LoginLocationState } from '@/shared/types/routes.types';
import { useAppDispatch } from '@/store/hooks';
import { userSet } from '@/store/sessionSlice';
import { isPatientProfileTab } from '@/utils/patientProfile';
import {
  caseReviewPath,
  HOME_PATH_BY_ROLE,
  isPathAllowedForRole,
  newCasePath,
  patientProfilePath,
  predictionRunPath,
  ROUTES,
} from './paths';

export function LoginRoute() {
  const location = useLocation();
  const navigate = useNavigate();
  const dispatch = useAppDispatch();
  const from = (location.state as LoginLocationState)?.from;

  const handleLoginSuccess = (user: CurrentUser) => {
    const target =
      from && isPathAllowedForRole(from.pathname, user.role)
        ? `${from.pathname}${from.search}${from.hash}`
        : HOME_PATH_BY_ROLE[user.role];
    dispatch(userSet(user));
    navigate(target, { replace: true });
  };

  return <LoginPage onLoginSuccess={handleLoginSuccess} />;
}

export function AcceptInvitationRoute() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get('token')?.trim() || null;

  return (
    <SetPasswordPage token={token} onGoToLogin={() => navigate(ROUTES.login, { replace: true })} />
  );
}

export function ForbiddenRoute() {
  const navigate = useNavigate();

  return <ForbiddenPage onGoHome={() => navigate(ROUTES.home, { replace: true })} />;
}

export function HomeRoute() {
  const user = useCurrentUser();
  const homePath = HOME_PATH_BY_ROLE[user.role];

  if (homePath !== ROUTES.home) {
    return <Navigate to={homePath} replace />;
  }

  return <HomePage />;
}

export function DoctorDashboardRoute() {
  const navigate = useNavigate();

  return (
    <DoctorDashboardPage
      getPatientHref={(patient) => patientProfilePath(patient.id)}
      onPatientOpen={(patient, event) => {
        event.preventDefault();
        navigate(patientProfilePath(patient.id));
      }}
    />
  );
}

export function CaseReviewRoute() {
  const { patientId = '', caseId = '' } = useParams();
  const navigate = useNavigate();

  return (
    <CaseReviewPage
      key={`${patientId}/${caseId}`}
      patientId={patientId}
      caseId={caseId}
      onBack={() => navigate(patientProfilePath(patientId, 'diagnostics'))}
      onRunCreated={(runId) => navigate(predictionRunPath(patientId, caseId, runId))}
    />
  );
}

export function NewCaseRoute() {
  const { patientId = '' } = useParams();
  const navigate = useNavigate();

  return (
    <NewCasePage
      key={patientId}
      patientId={patientId}
      onCancel={() => navigate(patientProfilePath(patientId))}
      onCreated={(caseId) => navigate(caseReviewPath(patientId, caseId), { replace: true })}
    />
  );
}

export function PredictionRunRoute() {
  const { patientId = '', caseId = '', runId = '' } = useParams();
  const navigate = useNavigate();

  return (
    <PredictionRunPage
      key={runId}
      patientId={patientId}
      runId={runId}
      onBack={() => navigate(caseReviewPath(patientId, caseId))}
      onRunCreated={(nextRunId) => navigate(predictionRunPath(patientId, caseId, nextRunId))}
    />
  );
}

export function PatientProfileRoute() {
  const { patientId = '', tab } = useParams();
  const navigate = useNavigate();

  if (!isPatientProfileTab(tab)) {
    return <Navigate to={patientProfilePath(patientId, DEFAULT_PATIENT_PROFILE_TAB)} replace />;
  }

  return (
    <PatientProfilePage
      key={patientId}
      patientId={patientId}
      activeTab={tab}
      getTabHref={(nextTab) => patientProfilePath(patientId, nextTab)}
      onTabNavigate={(nextTab, event) => {
        event.preventDefault();
        navigate(patientProfilePath(patientId, nextTab));
      }}
      backHref={ROUTES.doctor.dashboard}
      onBack={(event) => {
        event.preventDefault();
        navigate(ROUTES.doctor.dashboard);
      }}
      onNewCase={() => navigate(newCasePath(patientId))}
      onCaseSelect={(caseId) => navigate(caseReviewPath(patientId, caseId))}
    />
  );
}
