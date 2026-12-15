import { useEffect, useState } from 'react';

import { getCase, listPatientCases, listPatientLabReports, replaceAnamnesis } from '@/api/cases';
import { getPatient, replacePatient } from '@/api/patients';
import { ANAMNESIS_SAVED_NOTICE } from '@/constants/anamnesis.constants';
import {
  IDLE_ANAMNESIS_STATE,
  IDLE_SECTION_STATE,
  VITALS_FROM_CASE_NOTE,
} from '@/constants/patientProfile.constants';
import type { AnamnesisValues } from '@/shared/types/cases.types';
import type { PersonalInfoValues } from '@/shared/types/forms.types';
import type {
  AnamnesisSectionState,
  LoadedProfile,
  PatientProfileData,
  ProfileSectionState,
} from '@/shared/types/patientProfile.types';
import { getFieldErrors } from '@/utils/apiErrors';
import { getErrorMessage } from '@/utils/getErrorMessage';
import { toPendingLabResults } from '@/utils/labOrders';
import { toClinicalCaseOption } from '@/utils/mappers/clinicalCases';
import { toLabResult } from '@/utils/mappers/labReports';
import { toBannerPatient, toPatientInput, toPersonalInfoValues } from '@/utils/mappers/patient';
import { getLatestVitalSigns } from '@/utils/patientProfile';
import { validateAnamnesis } from '@/utils/validation/anamnesis';
import { usePatientLabOrders } from './usePatientLabOrders';

async function loadCases(patientId: string, signal: AbortSignal) {
  const cases = await listPatientCases(patientId, signal);
  const latestCase = cases[0] ? await getCase(cases[0].id, signal) : null;
  return { cases, latestCase };
}

export function usePatientProfile(patientId: string): PatientProfileData {
  const [refreshKey, setRefreshKey] = useState(0);
  const [profile, setProfile] = useState<LoadedProfile | null>(null);
  const [personalState, setPersonalState] = useState<ProfileSectionState>(IDLE_SECTION_STATE);
  const [anamnesisState, setAnamnesisState] = useState<AnamnesisSectionState>(IDLE_ANAMNESIS_STATE);

  useEffect(() => {
    const controller = new AbortController();
    const key = refreshKey;

    void Promise.allSettled([
      getPatient(patientId, controller.signal),
      loadCases(patientId, controller.signal),
      listPatientLabReports(patientId, controller.signal),
    ]).then(([patientResult, casesResult, labResult]) => {
      if (controller.signal.aborted) return;
      setProfile({
        key,
        patient: patientResult.status === 'fulfilled' ? patientResult.value : null,
        error: patientResult.status === 'rejected' ? getErrorMessage(patientResult.reason) : null,
        cases: casesResult.status === 'fulfilled' ? casesResult.value.cases : [],
        latestCase: casesResult.status === 'fulfilled' ? casesResult.value.latestCase : null,
        casesError: casesResult.status === 'rejected' ? getErrorMessage(casesResult.reason) : null,
        labReports: labResult.status === 'fulfilled' ? labResult.value : [],
        labError: labResult.status === 'rejected' ? getErrorMessage(labResult.reason) : null,
      });
    });

    return () => controller.abort();
  }, [patientId, refreshKey]);

  const patient = profile?.patient ?? null;
  const latestCase = profile?.latestCase ?? null;
  const vitals = latestCase ? getLatestVitalSigns(latestCase.vitalSigns) : null;
  const canEdit = patient?.status === 'active';

  const reloadLabReports = () => {
    listPatientLabReports(patientId)
      .then((labReports) =>
        setProfile((current) => current && { ...current, labReports, labError: null }),
      )
      .catch((reason: unknown) =>
        setProfile((current) => current && { ...current, labError: getErrorMessage(reason) }),
      );
  };

  const labOrders = usePatientLabOrders(patientId, canEdit, reloadLabReports);

  const savePersonalInfo = async (values: PersonalInfoValues) => {
    setPersonalState({ isEditing: true, isSaving: true, saveError: null, fieldErrors: {} });
    try {
      const updated = await replacePatient(patientId, toPatientInput(values));
      setProfile((current) => current && { ...current, patient: updated });
      setPersonalState(IDLE_SECTION_STATE);
    } catch (error) {
      setPersonalState({
        isEditing: true,
        isSaving: false,
        saveError: getErrorMessage(error),
        fieldErrors: getFieldErrors<PersonalInfoValues>(error),
      });
    }
  };

  const saveAnamnesis = async (values: AnamnesisValues) => {
    if (!latestCase) return;
    const fieldErrors = validateAnamnesis(values);
    if (Object.keys(fieldErrors).length > 0) {
      setAnamnesisState({ ...IDLE_ANAMNESIS_STATE, fieldErrors });
      return;
    }
    setAnamnesisState({ ...IDLE_ANAMNESIS_STATE, isSaving: true });
    try {
      const anamnesis = await replaceAnamnesis(latestCase.id, values);
      setProfile((current) =>
        current?.latestCase
          ? { ...current, latestCase: { ...current.latestCase, anamnesis } }
          : current,
      );
      setAnamnesisState({ ...IDLE_ANAMNESIS_STATE, notice: ANAMNESIS_SAVED_NOTICE });
    } catch (error) {
      setAnamnesisState({
        ...IDLE_ANAMNESIS_STATE,
        saveError: getErrorMessage(error),
        fieldErrors: getFieldErrors<AnamnesisValues>(error),
      });
    }
  };

  return {
    patient: patient && toBannerPatient(patient),
    isLoading: profile?.key !== refreshKey,
    error: profile?.key === refreshKey ? profile.error : null,
    onRetry: () => setRefreshKey((key) => key + 1),
    personalInfo: patient && {
      values: toPersonalInfoValues(patient),
      canEdit,
      ...personalState,
      onEdit: () => setPersonalState({ ...IDLE_SECTION_STATE, isEditing: true }),
      onCancel: () => setPersonalState(IDLE_SECTION_STATE),
      onSave: savePersonalInfo,
    },
    vitalSigns: {
      vitals,
      measuredAt: vitals?.createdAt ?? null,
      isEditing: false,
      canEdit: false,
      notice: canEdit ? VITALS_FROM_CASE_NOTE : null,
    },
    anamnesis: latestCase && {
      caseId: latestCase.id,
      anamnesis: latestCase.anamnesis,
      ...anamnesisState,
      onSave: saveAnamnesis,
    },
    laboratory: {
      results: [
        ...toPendingLabResults(labOrders.order),
        ...(profile?.labReports.map(toLabResult) ?? []),
      ],
      error: profile?.labError ?? null,
      orders: labOrders,
    },
    diagnostics: {
      cases: profile?.cases.map(toClinicalCaseOption) ?? [],
      error: profile?.casesError ?? null,
    },
  };
}
