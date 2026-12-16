import {
  DEFAULT_RETRY_AFTER_MS,
  RUN_START_ERRORS,
  RUN_STATUSES,
} from '@/constants/predictionRun.constants';
import type {
  DiseaseHypothesis,
  ExplanationRecord,
  PredictionRun,
  PredictionRunPoll,
} from '@/shared/types/predictions.types';
import { getJson, request, toApiError } from '@/utils/http';
import { isNullableString, isOneOf, isRecord } from '@/utils/typeGuards';

const API_URL = '/api/v1';
const EXPLANATION_METHODS = ['shap', 'lime'] as const;

function toHypothesis(value: unknown): DiseaseHypothesis | null {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.rank !== 'number' ||
    typeof value.score !== 'number' ||
    !isRecord(value.disease)
  ) {
    return null;
  }
  const { disease } = value;
  if (
    typeof disease.id !== 'string' ||
    typeof disease.orphaCode !== 'string' ||
    typeof disease.name !== 'string' ||
    !isNullableString(disease.icdCode) ||
    !isNullableString(disease.inheritanceType)
  ) {
    return null;
  }
  return {
    id: value.id,
    rank: value.rank,
    score: value.score,
    alertThreshold: typeof value.alertThreshold === 'number' ? value.alertThreshold : null,
    aboveThreshold: typeof value.aboveThreshold === 'boolean' ? value.aboveThreshold : null,
    weakSignal: value.weakSignal === true,
    disease: {
      id: disease.id,
      orphaCode: disease.orphaCode,
      name: disease.name,
      icdCode: disease.icdCode,
      inheritanceType: disease.inheritanceType,
    },
  };
}

function toPredictionRun(value: unknown): PredictionRun {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.caseId !== 'string' ||
    !isOneOf(RUN_STATUSES, value.status) ||
    !isNullableString(value.errorMessage) ||
    !Array.isArray(value.hypotheses)
  ) {
    throw new Error('Unable to load prediction run: invalid response');
  }
  const model = isRecord(value.modelVersion) ? value.modelVersion : {};
  return {
    id: value.id,
    caseId: value.caseId,
    status: value.status,
    errorMessage: value.errorMessage,
    model: {
      name: typeof model.name === 'string' ? model.name : '',
      version: typeof model.version === 'string' ? model.version : '',
    },
    hypotheses: value.hypotheses
      .map(toHypothesis)
      .filter((hypothesis): hypothesis is DiseaseHypothesis => hypothesis !== null),
  };
}

function toNumber(value: unknown) {
  return typeof value === 'number' ? value : 0;
}

function toExplanation(value: unknown): ExplanationRecord | null {
  if (!isRecord(value) || !isOneOf(EXPLANATION_METHODS, value.method) || !isRecord(value.data)) {
    return null;
  }
  const { textFeatures, labFeatures } = value.data;
  return {
    method: value.method,
    isDemo: value.data.demo === true,
    textFeatures: (Array.isArray(textFeatures) ? textFeatures : [])
      .filter(isRecord)
      .filter((feature) => typeof feature.token === 'string')
      .map((feature) => ({ token: String(feature.token), shapValue: toNumber(feature.shapValue) })),
    labFeatures: (Array.isArray(labFeatures) ? labFeatures : [])
      .filter(isRecord)
      .filter((feature) => typeof feature.analyte === 'string')
      .map((feature) => ({
        analyte: String(feature.analyte),
        value: ['boolean', 'number', 'string'].includes(typeof feature.value)
          ? (feature.value as ExplanationRecord['labFeatures'][number]['value'])
          : null,
        unit: typeof feature.unit === 'string' ? feature.unit : null,
        shapValue: toNumber(feature.shapValue),
      })),
  };
}

export async function createPredictionRun(caseId: string, signal?: AbortSignal): Promise<string> {
  const response = await fetch(`${API_URL}/cases/${encodeURIComponent(caseId)}/prediction-runs`, {
    method: 'POST',
    credentials: 'include',
    signal,
  });
  if (response.ok) {
    return toPredictionRun(await response.json()).id;
  }

  if (response.status === 409) {
    const problem: unknown = await response
      .clone()
      .json()
      .catch(() => null);
    if (
      isRecord(problem) &&
      problem.code === 'PREDICTION_RUN_IN_PROGRESS' &&
      typeof problem.existingRunId === 'string'
    ) {
      return problem.existingRunId;
    }
  }
  throw await toApiError(response, 'Unable to start the analysis', RUN_START_ERRORS);
}

export async function getPredictionRun(
  runId: string,
  signal?: AbortSignal,
): Promise<PredictionRunPoll> {
  const response = await request(
    `${API_URL}/prediction-runs/${encodeURIComponent(runId)}`,
    'Unable to load prediction run',
    { signal },
    { NOT_FOUND: 'Prediction run not found.' },
  );
  const retryAfter = Number(response.headers.get('Retry-After'));
  return {
    run: toPredictionRun(await response.json()),
    retryAfterMs: retryAfter > 0 ? retryAfter * 1000 : DEFAULT_RETRY_AFTER_MS,
  };
}

export async function listHypothesisExplanations(
  hypothesisId: string,
  signal?: AbortSignal,
): Promise<ExplanationRecord[]> {
  const body = await getJson(
    `${API_URL}/hypotheses/${encodeURIComponent(hypothesisId)}/explanations`,
    'Unable to load explanations',
    signal,
  );
  if (!isRecord(body) || !Array.isArray(body.items)) {
    throw new Error('Unable to load explanations: invalid response');
  }
  return body.items
    .map(toExplanation)
    .filter((explanation): explanation is ExplanationRecord => explanation !== null);
}
