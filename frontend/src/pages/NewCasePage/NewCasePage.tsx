import { PAGE_TITLES } from '@/constants/pageTitles.constants';
import { useDocumentTitle } from '@/shared/hooks/useDocumentTitle';
import { useNewCase } from '@/shared/hooks/useNewCase';
import type { NewCasePageProps } from '@/shared/types/newCase.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { NewCaseWizard } from '@/shared/ui/organisms/NewCaseWizard/NewCaseWizard';
import styles from '../CaseReviewPage/CaseReviewPage.module.scss';

export function NewCasePage({ patientId, onCancel, onCreated }: NewCasePageProps) {
  useDocumentTitle(PAGE_TITLES.newCase);
  const { patient, isLoading, error, onRetry, ...wizard } = useNewCase(patientId, onCreated);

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

      {isLoading && (
        <p className={styles.status} role="status">
          Loading patient…
        </p>
      )}

      {patient && <NewCaseWizard patient={patient} onCancel={onCancel} {...wizard} />}
    </div>
  );
}
