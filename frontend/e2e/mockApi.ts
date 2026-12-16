import type { Page, Route } from '@playwright/test';

export const PATIENT_ID = '7f3a2c10-0000-4000-8000-000000000001';
export const CASE_ID = 'c1d2e3f4-0000-4000-8000-000000000002';
export const RUN_ID = 'a9b8c7d6-0000-4000-8000-000000000003';
export const HYPOTHESIS_ID = 'h0000001-0000-4000-8000-000000000004';
export const LAB_ORDER_ID = 'b1b2b3b4-0000-4000-8000-000000000006';

const NOW = '2026-11-20T09:30:00Z';

const user = {
  id: 'doctor-1',
  name: 'Anna',
  surname: 'Novak',
  email: 'anna.novak@clinic.example',
  role: 'clinician',
  avatarUrl: null,
};

const patient = {
  id: PATIENT_ID,
  name: 'Maria',
  surname: 'Kowalska',
  age: 9,
  sex: 'female',
  status: 'active',
  photoUrl: null,
  lastVisitAt: NOW,
  birthDate: '2017-03-14',
  email: 'maria.kowalska@example.com',
  phoneNumber: null,
  createdOn: NOW,
  archivedAt: null,
};

const anamnesis = {
  chiefComplaint: 'Progressive proximal muscle weakness and frequent falls',
  symptomsDuration: 'Eight months',
  clinicalNotes: 'Gowers sign present, calf pseudohypertrophy.',
  familyHistory: null,
  medications: null,
  pastMedicalHistory: null,
  allergies: null,
};

const runBase = {
  id: RUN_ID,
  caseId: CASE_ID,
  modelVersion: { id: 'model-1', name: 'evidea-stub (demo)', version: '0.1.0-demo' },
  initiatedBy: { id: user.id, name: user.name, surname: user.surname },
  createdAt: NOW,
  startedAt: NOW,
  completedAt: null,
  errorMessage: null,
};

const hypotheses = [
  {
    id: HYPOTHESIS_ID,
    rank: 1,
    score: 0.71,
    alertThreshold: null,
    aboveThreshold: null,
    weakSignal: false,
    disease: {
      id: 'disease-1',
      orphaCode: '98896',
      name: 'Duchenne muscular dystrophy',
      icdCode: 'G71.0',
      inheritanceType: 'X-linked recessive',
    },
  },
  {
    id: 'h0000002-0000-4000-8000-000000000005',
    rank: 2,
    score: 0.19,
    alertThreshold: null,
    aboveThreshold: null,
    weakSignal: false,
    disease: {
      id: 'disease-2',
      orphaCode: '98895',
      name: 'Becker muscular dystrophy',
      icdCode: 'G71.0',
      inheritanceType: 'X-linked recessive',
    },
  },
];

const explanation = {
  id: 'explanation-1',
  method: 'shap',
  summary: 'Demo explanation',
  createdAt: NOW,
  data: {
    textFeatures: [
      { token: 'weakness', shapValue: 0.21 },
      { token: 'falls', shapValue: 0.12 },
    ],
    labFeatures: [{ analyte: 'Creatine kinase', value: 12000, unit: 'U/L', shapValue: 0.3 }],
    disclaimer: 'Feature associations, not causal proof.',
    demo: true,
  },
};

const labCatalog = {
  categories: [
    {
      id: 'category-hem',
      code: 'HEM',
      name: 'Hematology',
      panels: [
        { id: 'panel-cbc', code: 'CBC', name: 'Complete blood count', analytes: [] },
        { id: 'panel-diff', code: 'DIFF', name: 'White blood cell differential', analytes: [] },
      ],
    },
    {
      id: 'category-uri',
      code: 'URI',
      name: 'Urine',
      panels: [{ id: 'panel-ua', code: 'UA', name: 'Urinalysis', analytes: [] }],
    },
  ],
};

const hemoglobin = {
  id: 'analyte-hgb',
  code: 'HGB',
  name: 'Hemoglobin',
  unit: 'g/dL',
  dataType: 'numeric',
};

function labReport(id: string, collectedAt: string, value: number) {
  return {
    id,
    panel: { id: 'panel-cbc', code: 'CBC', name: 'Complete blood count' },
    collectedAt,
    createdAt: NOW,
    results: [{ id: `${id}-hgb`, analyte: hemoglobin, value }],
  };
}

const deliveredReports = [
  labReport('report-now', NOW, 14.2),
  labReport('report-60', '2026-09-21T09:30:00Z', 13.9),
  labReport('report-180', '2026-05-24T09:30:00Z', 14.4),
];

function labOrder(status: string, panelCodes: string[], reportCount = 0) {
  const panels = labCatalog.categories
    .flatMap((category) => category.panels)
    .filter((panel) => panelCodes.includes(panel.code))
    .map(({ id, code, name }) => ({ id, code, name }));
  return {
    id: LAB_ORDER_ID,
    patientId: PATIENT_ID,
    status,
    panels,
    orderedBy: { id: user.id, name: user.name, surname: user.surname },
    reportCount,
    createdAt: NOW,
    startedAt: status === 'pending' ? null : NOW,
    completedAt: status === 'completed' ? NOW : null,
    errorMessage: null,
  };
}

function json(route: Route, body: unknown, status = 200, headers: Record<string, string> = {}) {
  return route.fulfill({
    status,
    contentType: 'application/json',
    headers,
    body: JSON.stringify(body),
  });
}

export interface MockApiOptions {
  explanationStatus?: number;
  onLabOrder?: () => void;
}

export async function mockApi(
  page: Page,
  { explanationStatus = 200, onLabOrder }: MockApiOptions = {},
) {
  let runPolls = 0;
  let orderPolls = 0;
  let orderedPanels: string[] | null = null;

  await page.route(/fonts\.(googleapis|gstatic)\.com/, (route) => route.abort());

  await page.route('**/api/v1/**', (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();

    if (pathname === '/api/v1/me') return json(route, user);
    if (pathname === `/api/v1/patients/${PATIENT_ID}`) return json(route, patient);
    if (pathname === `/api/v1/patients/${PATIENT_ID}/cases`) {
      return json(route, {
        items: [
          {
            id: CASE_ID,
            patientId: PATIENT_ID,
            createdAt: NOW,
            updatedAt: NOW,
            chiefComplaint: anamnesis.chiefComplaint,
            labReportCount: 0,
            latestRunStatus: null,
          },
        ],
        meta: { page: 1, pageSize: 100, totalItems: 1, totalPages: 1 },
      });
    }
    const labsDelivered = orderedPanels !== null && orderPolls >= 2;
    if (pathname === `/api/v1/patients/${PATIENT_ID}/lab-reports`)
      return json(route, { items: labsDelivered ? deliveredReports : [] });
    if (pathname === `/api/v1/patients/${PATIENT_ID}/lab-orders` && method === 'POST') {
      onLabOrder?.();
      orderedPanels = labCatalog.categories.flatMap((category) =>
        category.panels.map((panel) => panel.code),
      );
      orderPolls = 0;
      return json(route, labOrder('pending', orderedPanels), 202, { 'Retry-After': '1' });
    }
    if (pathname === `/api/v1/patients/${PATIENT_ID}/lab-orders`) {
      return json(route, { items: orderedPanels ? [labOrder('pending', orderedPanels)] : [] });
    }
    if (pathname === `/api/v1/lab-orders/${LAB_ORDER_ID}` && orderedPanels) {
      orderPolls += 1;
      const status = orderPolls >= 2 ? 'completed' : 'processing';
      return json(route, labOrder(status, orderedPanels, orderPolls >= 2 ? 3 : 0), 200, {
        'Retry-After': '1',
      });
    }
    if (pathname === `/api/v1/cases/${CASE_ID}`) {
      return json(route, {
        id: CASE_ID,
        patientId: PATIENT_ID,
        anamnesis,
        vitalSigns: [],
        labReports: [],
      });
    }
    if (pathname === `/api/v1/cases/${CASE_ID}/prediction-runs` && method === 'POST') {
      return json(route, { ...runBase, status: 'pending', hypotheses: [] }, 202);
    }
    if (pathname === `/api/v1/prediction-runs/${RUN_ID}`) {
      runPolls += 1;
      if (runPolls === 1) {
        return json(route, { ...runBase, status: 'processing', hypotheses: [] }, 200, {
          'Retry-After': '1',
        });
      }
      return json(route, { ...runBase, status: 'completed', completedAt: NOW, hypotheses });
    }
    if (pathname.startsWith('/api/v1/hypotheses/') && pathname.endsWith('/explanations')) {
      if (explanationStatus !== 200) {
        return json(
          route,
          { status: explanationStatus, code: 'INTERNAL_ERROR' },
          explanationStatus,
        );
      }
      const isTop = pathname.includes(HYPOTHESIS_ID);
      return json(route, { items: isTop ? [explanation] : [] });
    }

    return json(route, { status: 404, code: 'NOT_FOUND', title: `Unmocked ${pathname}` }, 404);
  });
}
