import { PAGE_TITLES } from '@/constants/pageTitles.constants';
import { useDocumentTitle } from '@/shared/hooks/useDocumentTitle';
import { usePredictionRun } from '@/shared/hooks/usePredictionRun';
import type { PredictionRunPageProps } from '@/shared/types/predictions.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import { PredictionRunError } from '@/shared/ui/components/PredictionRunError/PredictionRunError';
import { CaseSubmissionProgress } from '@/shared/ui/organisms/CaseSubmissionProgress/CaseSubmissionProgress';
import { PredictionReport } from '@/shared/ui/organisms/PredictionReport/PredictionReport';
import styles from '../CaseReviewPage/CaseReviewPage.module.scss';

export function PredictionRunPage({
  patientId,
  runId,
  onBack,
  onRunCreated,
}: PredictionRunPageProps) {
  useDocumentTitle(PAGE_TITLES.predictionRun);
  const {
    patientName,
    run,
    explanations,
    isDemo,
    clinicalFactors,
    labFactors,
    factorsError,
    isLoading,
    error,
    isRetrying,
    retryError,
    onReload,
    onRerun,
    onExplanationRetry,
  } = usePredictionRun(patientId, runId, onRunCreated);

  if (error) {
    return (
      <div className={styles.page}>
        <div className={styles.error} role="alert">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={onReload}>
            Try again
          </Button>
        </div>
      </div>
    );
  }

  if (isLoading || !run) {
    return (
      <p className={styles.status} role="status">
        Loading diagnostic analysis…
      </p>
    );
  }

  if (run.status === 'pending' || run.status === 'processing') {
    return <CaseSubmissionProgress stage={run.status} patientName={patientName} />;
  }

  if (run.status === 'failed' || run.status === 'unsupported') {
    return (
      <PredictionRunError
        outcome={run.status}
        message={run.errorMessage}
        isRetrying={isRetrying}
        retryError={retryError}
        onRetry={onRerun}
        onBack={onBack}
      />
    );
  }

  return (
    <div className={styles.page}>
      <Button
        variant="tertiary"
        icon={<Icon name="arrow_back" />}
        className={styles.back}
        onClick={onBack}
      >
        Back to Clinical Data
      </Button>
      <PredictionReport
        hypotheses={run.hypotheses}
        explanations={explanations}
        clinicalFactors={clinicalFactors}
        labFactors={labFactors}
        factorsError={factorsError}
        isDemo={isDemo}
        onExplanationRetry={onExplanationRetry}
      />
    </div>
  );
}
