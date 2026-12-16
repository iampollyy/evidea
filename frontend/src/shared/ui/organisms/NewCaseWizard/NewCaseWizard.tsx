import { NEW_CASE_COPY, NEW_CASE_STEPS } from '@/constants/newCase.constants';
import type { AnamnesisValues, VitalSignsValues } from '@/shared/types/cases.types';
import type { FormErrors } from '@/shared/types/forms.types';
import type { LabResult } from '@/shared/types/labResults.types';
import type { NewCaseStep } from '@/shared/types/newCase.types';
import type { ProgressStepStatus } from '@/shared/types/predictions.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import { ProgressStep } from '@/shared/ui/atoms/ProgressStep/ProgressStep';
import {
  PatientBanner,
  type PatientBannerPatient,
} from '@/shared/ui/components/PatientBanner/PatientBanner';
import { AnamnesisForm } from '@/shared/ui/organisms/AnamnesisForm/AnamnesisForm';
import { LabResultsTable } from '@/shared/ui/organisms/LabResultsTable/LabResultsTable';
import { VitalSignsForm } from '@/shared/ui/organisms/VitalSignsForm/VitalSignsForm';
import styles from './NewCaseWizard.module.scss';

export interface NewCaseWizardProps {
  patient: PatientBannerPatient;
  step: NewCaseStep;
  vitals: VitalSignsValues | null;
  anamnesis: AnamnesisValues | null;
  anamnesisErrors: FormErrors<AnamnesisValues>;
  vitalsErrors: FormErrors<VitalSignsValues>;
  labResults: LabResult[];
  labError: string | null;
  isSubmitting: boolean;
  submitError: string | null;
  onVitalsSave: (values: VitalSignsValues) => void;
  onAnamnesisSave: (values: AnamnesisValues) => void;
  onBack: () => void;
  onCancel: () => void;
  onSubmit: () => void;
}

function getStepStatus(index: number, activeIndex: number): ProgressStepStatus {
  if (index < activeIndex) return 'done';
  if (index === activeIndex) return 'active';
  return 'upcoming';
}

export function NewCaseWizard({
  patient,
  step,
  vitals,
  anamnesis,
  anamnesisErrors,
  vitalsErrors,
  labResults,
  labError,
  isSubmitting,
  submitError,
  onVitalsSave,
  onAnamnesisSave,
  onBack,
  onCancel,
  onSubmit,
}: NewCaseWizardProps) {
  const activeIndex = NEW_CASE_STEPS.findIndex(({ id }) => id === step);

  return (
    <section className={styles.section} aria-labelledby="new-case-title">
      <header className={styles.header}>
        <div>
          <h1 id="new-case-title" className={styles.title}>
            {NEW_CASE_COPY.title}
          </h1>
          <p className={styles.subtitle}>{NEW_CASE_COPY.subtitle}</p>
        </div>
        <ol className={styles.steps}>
          {NEW_CASE_STEPS.map(({ id, label }, index) => (
            <li key={id}>
              <ProgressStep status={getStepStatus(index, activeIndex)}>{label}</ProgressStep>
            </li>
          ))}
        </ol>
      </header>

      <PatientBanner patient={patient} />

      {step === 'vitals' && (
        <VitalSignsForm
          vitals={vitals}
          isEditing
          saveError={submitError}
          fieldErrors={vitalsErrors}
          onCancel={onCancel}
          onSave={onVitalsSave}
        />
      )}

      {step === 'anamnesis' && (
        <AnamnesisForm
          anamnesis={anamnesis}
          saveError={submitError}
          fieldErrors={anamnesisErrors}
          onCancel={onBack}
          onSave={onAnamnesisSave}
        />
      )}

      {step === 'laboratory' && (
        <>
          {labError && (
            <p className={styles.error} role="alert">
              {labError}
            </p>
          )}
          <LabResultsTable results={labResults} />
          <p className={styles.note}>
            {labResults.length === 0 && !labError
              ? NEW_CASE_COPY.noLabsNote
              : NEW_CASE_COPY.labNote}
          </p>
          {submitError && (
            <p className={styles.error} role="alert">
              {submitError}
            </p>
          )}
          <footer className={styles.footer}>
            <Button
              variant="tertiary"
              icon={<Icon name="arrow_back" />}
              disabled={isSubmitting}
              onClick={onBack}
            >
              Back to Anamnesis
            </Button>
            <Button disabled={isSubmitting} onClick={onSubmit}>
              {isSubmitting ? 'Creating case…' : 'Create Clinical Case'}
              <Icon name="arrow_forward" className={styles.submitIcon} />
            </Button>
          </footer>
        </>
      )}
    </section>
  );
}
