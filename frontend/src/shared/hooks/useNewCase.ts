import { useEffect, useState } from 'react';

import { createCase, getCase, listPatientCases, listPatientLabReports } from '@/api/cases';
import { getPatient } from '@/api/patients';
import { STABLE_ANAMNESIS_FIELDS } from '@/constants/anamnesis.constants';
import { FIRST_NEW_CASE_STEP } from '@/constants/newCase.constants';
import type { AnamnesisValues, VitalSignsValues } from '@/shared/types/cases.types';
import type { LoadedNewCase, NewCaseData, NewCaseStep } from '@/shared/types/newCase.types';
import type { FormErrors } from '@/shared/types/forms.types';
import { getFieldErrors } from '@/utils/apiErrors';
import { getErrorMessage } from '@/utils/getErrorMessage';
import { toAnamnesisFormValues, toAnamnesisValues } from '@/utils/mappers/anamnesis';
import { toLabResult } from '@/utils/mappers/labReports';
import { toBannerPatient } from '@/utils/mappers/patient';
import { validateAnamnesis } from '@/utils/validation/anamnesis';

const PREVIOUS_STEP: Record<NewCaseStep, NewCaseStep | null> = {
  vitals: null,
  anamnesis: 'vitals',
  laboratory: 'anamnesis',
};

async function loadPreviousAnamnesis(patientId: string, signal: AbortSignal) {
  const [latest] = await listPatientCases(patientId, signal);
  if (!latest) return null;
  const { anamnesis } = await getCase(latest.id, signal);
  return STABLE_ANAMNESIS_FIELDS.reduce<AnamnesisValues>(
    (values, field) => ({ ...values, [field]: anamnesis[field] }),
    toAnamnesisValues(toAnamnesisFormValues(null)),
  );
}

function hasMeasurements(values: VitalSignsValues) {
  return Object.values(values).some((value) => value !== null);
}

export function useNewCase(patientId: string, onCreated: (caseId: string) => void): NewCaseData {
  const [refreshKey, setRefreshKey] = useState(0);
  const [loaded, setLoaded] = useState<LoadedNewCase | null>(null);
  const [step, setStep] = useState<NewCaseStep>(FIRST_NEW_CASE_STEP);
  const [vitals, setVitals] = useState<VitalSignsValues | null>(null);
  const [anamnesis, setAnamnesis] = useState<AnamnesisValues | null>(null);
  const [anamnesisErrors, setAnamnesisErrors] = useState<FormErrors<AnamnesisValues>>({});
  const [vitalsErrors, setVitalsErrors] = useState<FormErrors<VitalSignsValues>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const key = refreshKey;

    void Promise.allSettled([
      getPatient(patientId, controller.signal),
      loadPreviousAnamnesis(patientId, controller.signal),
      listPatientLabReports(patientId, controller.signal),
    ]).then(([patientResult, anamnesisResult, labResult]) => {
      if (controller.signal.aborted) return;
      setLoaded({
        key,
        patient: patientResult.status === 'fulfilled' ? patientResult.value : null,
        previousAnamnesis: anamnesisResult.status === 'fulfilled' ? anamnesisResult.value : null,
        labReports: labResult.status === 'fulfilled' ? labResult.value : [],
        error: patientResult.status === 'rejected' ? getErrorMessage(patientResult.reason) : null,
        labError: labResult.status === 'rejected' ? getErrorMessage(labResult.reason) : null,
      });
    });

    return () => controller.abort();
  }, [patientId, refreshKey]);

  const isCurrent = loaded?.key === refreshKey;
  const patient = isCurrent ? loaded.patient : null;

  const saveAnamnesis = (values: AnamnesisValues) => {
    setAnamnesis(values);
    const errors = validateAnamnesis(values);
    setAnamnesisErrors(errors);
    if (Object.keys(errors).length === 0) setStep('laboratory');
  };

  const submit = async () => {
    if (!anamnesis) return;
    setIsSubmitting(true);
    setSubmitError(null);
    try {
      const created = await createCase(patientId, {
        anamnesis,
        vitalSigns: vitals && hasMeasurements(vitals) ? vitals : null,
      });
      onCreated(created.id);
    } catch (error) {
      const anamnesisFieldErrors = getFieldErrors<AnamnesisValues>(error, 'anamnesis');
      const vitalsFieldErrors = getFieldErrors<VitalSignsValues>(error, 'vitalSigns');
      setSubmitError(getErrorMessage(error));
      setAnamnesisErrors(anamnesisFieldErrors);
      setVitalsErrors(vitalsFieldErrors);
      if (Object.keys(vitalsFieldErrors).length > 0) setStep('vitals');
      else if (Object.keys(anamnesisFieldErrors).length > 0) setStep('anamnesis');
      setIsSubmitting(false);
    }
  };

  return {
    patient: patient && toBannerPatient(patient),
    step,
    vitals,
    anamnesis: anamnesis ?? (isCurrent ? loaded.previousAnamnesis : null),
    anamnesisErrors,
    vitalsErrors,
    labResults: isCurrent ? loaded.labReports.map(toLabResult) : [],
    labError: isCurrent ? loaded.labError : null,
    isSubmitting,
    submitError,
    isLoading: !isCurrent,
    error: isCurrent ? loaded.error : null,
    onRetry: () => setRefreshKey((key) => key + 1),
    onVitalsSave: (values) => {
      setVitals(values);
      setVitalsErrors({});
      setStep('anamnesis');
    },
    onAnamnesisSave: saveAnamnesis,
    onBack: () => {
      setSubmitError(null);
      setStep((current) => PREVIOUS_STEP[current] ?? current);
    },
    onSubmit: () => void submit(),
  };
}
