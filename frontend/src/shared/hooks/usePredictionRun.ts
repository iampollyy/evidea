import { useEffect, useState } from 'react';

import { getPatient } from '@/api/patients';
import {
  createPredictionRun,
  getPredictionRun,
  listHypothesisExplanations,
} from '@/api/predictions';
import { EXPLANATION_LOAD_ERROR } from '@/constants/predictionResults.constants';
import { OPEN_RUN_STATUSES, PATIENT_NAME_FALLBACK } from '@/constants/predictionRun.constants';
import type {
  ExplanationState,
  LoadedPredictionRun,
  PredictionRunData,
} from '@/shared/types/predictions.types';
import { getErrorMessage } from '@/utils/getErrorMessage';
import { toEvidenceFactors, toHypothesisExplanation } from '@/utils/mappers/predictions';
import { getTopHypothesis, isDemoModel } from '@/utils/predictions';

interface LoadedExplanation {
  state: ExplanationState;
  isDemo: boolean;
}

async function loadExplanation(
  hypothesisId: string,
  signal?: AbortSignal,
): Promise<LoadedExplanation> {
  try {
    const records = await listHypothesisExplanations(hypothesisId, signal);
    return {
      state: { status: 'ready', explanation: toHypothesisExplanation(records) },
      isDemo: records.some((record) => record.isDemo),
    };
  } catch (error) {
    return { state: { status: 'error', message: getErrorMessage(error) }, isDemo: false };
  }
}

export function usePredictionRun(
  patientId: string,
  runId: string,
  onRunCreated: (runId: string) => void,
): PredictionRunData {
  const [refreshKey, setRefreshKey] = useState(0);
  const [loaded, setLoaded] = useState<LoadedPredictionRun | null>(null);
  const [isRetrying, setIsRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const key = refreshKey;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const fail = (error: unknown) => {
      if (signal.aborted) return;
      setLoaded((current) => ({
        key,
        patientName: current?.patientName ?? '',
        run: current?.run ?? null,
        explanations: current?.explanations ?? {},
        isDemo: current?.isDemo ?? false,
        error: getErrorMessage(error),
      }));
    };

    const poll = async (patientName: string) => {
      const { run, retryAfterMs } = await getPredictionRun(runId, signal);
      if (signal.aborted) return;
      const isDemo = isDemoModel(run.model);

      if (OPEN_RUN_STATUSES.includes(run.status)) {
        setLoaded({ key, patientName, run, explanations: {}, isDemo, error: null });
        timer = setTimeout(() => void poll(patientName).catch(fail), retryAfterMs);
        return;
      }

      const explained = await Promise.all(
        run.hypotheses.map(async ({ id }) => [id, await loadExplanation(id, signal)] as const),
      );
      if (signal.aborted) return;
      setLoaded({
        key,
        patientName,
        run,
        explanations: Object.fromEntries(explained.map(([id, { state }]) => [id, state])),
        isDemo: isDemo || explained.some(([, explanation]) => explanation.isDemo),
        error: null,
      });
    };

    getPatient(patientId, signal)
      .then(({ name, surname }) => `${name} ${surname}`)
      .catch(() => PATIENT_NAME_FALLBACK)
      .then(poll)
      .catch(fail);

    return () => {
      controller.abort();
      if (timer) clearTimeout(timer);
    };
  }, [patientId, runId, refreshKey]);

  const isCurrent = loaded?.key === refreshKey;
  const run = isCurrent ? loaded.run : null;
  const explanations = isCurrent ? loaded.explanations : {};
  const topHypothesis = run ? getTopHypothesis(run.hypotheses) : null;
  const topState = topHypothesis ? explanations[topHypothesis.id] : undefined;
  const topExplanation = topState?.status === 'ready' ? topState.explanation : undefined;

  const rerun = async () => {
    if (!run) return;
    setIsRetrying(true);
    setRetryError(null);
    try {
      onRunCreated(await createPredictionRun(run.caseId));
    } catch (error) {
      setRetryError(getErrorMessage(error));
    } finally {
      setIsRetrying(false);
    }
  };

  const retryExplanation = async (hypothesisId: string) => {
    const key = refreshKey;
    const { state, isDemo } = await loadExplanation(hypothesisId);
    setLoaded((current) =>
      current?.key === key
        ? {
            ...current,
            explanations: { ...current.explanations, [hypothesisId]: state },
            isDemo: current.isDemo || isDemo,
          }
        : current,
    );
  };

  return {
    patientName: isCurrent ? loaded.patientName : '',
    run,
    explanations,
    isDemo: isCurrent ? loaded.isDemo : false,
    clinicalFactors: toEvidenceFactors(topExplanation, 'clinical'),
    labFactors: toEvidenceFactors(topExplanation, 'laboratory'),
    factorsError: topState?.status === 'error' ? EXPLANATION_LOAD_ERROR : null,
    isLoading: !isCurrent || !run,
    error: isCurrent ? loaded.error : null,
    isRetrying,
    retryError,
    onReload: () => setRefreshKey((key) => key + 1),
    onRerun: () => void rerun(),
    onExplanationRetry: (hypothesisId) => void retryExplanation(hypothesisId),
  };
}
