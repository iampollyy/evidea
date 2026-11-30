import { PAGE_TITLES } from '@/constants/pageTitles.constants';
import { useCaseReview } from '@/shared/hooks/useCaseReview';
import { useDocumentTitle } from '@/shared/hooks/useDocumentTitle';
import type { CaseReviewPageProps } from '@/shared/types/caseReview.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { CaseReviewSection } from '@/shared/ui/organisms/CaseReviewSection/CaseReviewSection';
import { CaseSubmissionProgress } from '@/shared/ui/organisms/CaseSubmissionProgress/CaseSubmissionProgress';
import styles from './CaseReviewPage.module.scss';

export function CaseReviewPage({ patientId, caseId, onBack, onRunCreated }: CaseReviewPageProps) {
  useDocumentTitle(PAGE_TITLES.caseReview);
  const {
    patient,
    patientName,
    anamnesis,
    labTests,
    hasVitalSigns,
    isLoading,
    error,
    onRetry,
    isSubmitting,
    submitError,
    onSubmit,
  } = useCaseReview(patientId, caseId, onRunCreated);

  if (isSubmitting) {
    return <CaseSubmissionProgress stage="submitting" patientName={patientName} />;
  }

  return (
    <div className={styles.page}>
      {error && (
        <div className={styles.error} role="alert">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Try again
          </Button>
        </div>
      )}

      {submitError && (
        <div className={styles.error} role="alert">
          <span>{submitError}</span>
        </div>
      )}

      {isLoading && (
        <p className={styles.status} role="status">
          Loading clinical case…
        </p>
      )}

      {patient && (
        <CaseReviewSection
          patient={patient}
          anamnesis={anamnesis}
          labTests={labTests}
          hasVitalSigns={hasVitalSigns}
          onBack={onBack}
          onSubmit={onSubmit}
        />
      )}
    </div>
  );
}
