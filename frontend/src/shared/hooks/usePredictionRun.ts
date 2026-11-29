import { useEffect, useState } from 'react';

import { getPatient } from '@/api/patients';
import {
  createPredictionRun,
  getPredictionRun,
  listHypothesisExplanations,
} from '@/api/predictions';
import { OPEN_RUN_STATUSES, PATIENT_NAME_FALLBACK } from '@/constants/predictionRun.constants';
import type {
  HypothesisExplanation,
  LoadedPredictionRun,
  PredictionRunData,
} from '@/shared/types/predictions.types';
import { getErrorMessage } from '@/utils/getErrorMessage';
import { toEvidenceFactors, toHypothesisExplanation } from '@/utils/mappers/predictions';
import { getTopHypothesis } from '@/utils/predictions';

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
        error: getErrorMessage(error),
      }));
    };

    const poll = async (patientName: string) => {
      const { run, retryAfterMs } = await getPredictionRun(runId, signal);
      if (signal.aborted) return;

      if (OPEN_RUN_STATUSES.includes(run.status)) {
        setLoaded({ key, patientName, run, explanations: {}, error: null });
        timer = setTimeout(() => void poll(patientName).catch(fail), retryAfterMs);
        return;
      }

      const explained = await Promise.all(
        run.hypotheses.map(async ({ id }) => {
          const records = await listHypothesisExplanations(id, signal).catch(() => []);
          return [id, toHypothesisExplanation(records)] as const;
        }),
      );
      if (signal.aborted) return;
      setLoaded({
        key,
        patientName,
        run,
        explanations: Object.fromEntries(explained) as Record<string, HypothesisExplanation>,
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
  const topExplanation = topHypothesis ? explanations[topHypothesis.id] : undefined;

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

  return {
    patientName: isCurrent ? loaded.patientName : '',
    run,
    explanations,
    clinicalFactors: toEvidenceFactors(topExplanation, 'clinical'),
    labFactors: toEvidenceFactors(topExplanation, 'laboratory'),
    isLoading: !isCurrent || !run,
    error: isCurrent ? loaded.error : null,
    isRetrying,
    retryError,
    onReload: () => setRefreshKey((key) => key + 1),
    onRerun: () => void rerun(),
  };
}
