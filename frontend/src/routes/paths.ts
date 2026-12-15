import type { UserRole } from '@/shared/types/auth.types';

export const ROUTES = {
  home: '/',
  login: '/login',
  acceptInvitation: '/accept-invitation',
  forbidden: '/forbidden',
  admin: {
    root: '/admin',
    doctors: '/admin/doctors',
  },
  doctor: {
    root: '/doctor',
    dashboard: '/doctor/dashboard',
    patient: '/doctor/patients/:patientId',
    patientTab: '/doctor/patients/:patientId/:tab',
    newCase: '/doctor/patients/:patientId/cases/new',
    caseReview: '/doctor/patients/:patientId/cases/:caseId/review',
    predictionRun: '/doctor/patients/:patientId/cases/:caseId/runs/:runId',
  },
} as const;

export function patientProfilePath(patientId: string, tab = 'overview') {
  return `/doctor/patients/${encodeURIComponent(patientId)}/${tab}`;
}

export function caseReviewPath(patientId: string, caseId: string) {
  return `/doctor/patients/${encodeURIComponent(patientId)}/cases/${encodeURIComponent(caseId)}/review`;
}

export function newCasePath(patientId: string) {
  return `/doctor/patients/${encodeURIComponent(patientId)}/cases/new`;
}

export function predictionRunPath(patientId: string, caseId: string, runId: string) {
  return `/doctor/patients/${encodeURIComponent(patientId)}/cases/${encodeURIComponent(caseId)}/runs/${encodeURIComponent(runId)}`;
}

export const HOME_PATH_BY_ROLE: Record<UserRole, string> = {
  admin: ROUTES.admin.root,
  clinician: ROUTES.doctor.root,
};

export function isPathAllowedForRole(pathname: string, role: UserRole) {
  return Object.entries(HOME_PATH_BY_ROLE).every(
    ([pathRole, rootPath]) =>
      pathRole === role || (pathname !== rootPath && !pathname.startsWith(`${rootPath}/`)),
  );
}
