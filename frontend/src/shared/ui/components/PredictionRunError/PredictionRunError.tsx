import { RUN_OUTCOME_COPY } from '@/constants/predictionRun.constants';
import type { RunOutcome } from '@/shared/types/predictions.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import styles from './PredictionRunError.module.scss';

export interface PredictionRunErrorProps {
  outcome: RunOutcome;
  message?: string | null;
  isRetrying?: boolean;
  retryError?: string | null;
  onRetry: () => void;
  onBack: () => void;
  className?: string;
}

export function PredictionRunError({
  outcome,
  message,
  isRetrying = false,
  retryError,
  onRetry,
  onBack,
  className,
}: PredictionRunErrorProps) {
  const { title, description } = RUN_OUTCOME_COPY[outcome];
  const classes = [styles.root, className].filter(Boolean).join(' ');

  return (
    <section className={classes} role="alert" aria-labelledby="prediction-run-error-title">
      <span className={styles.icon}>
        <Icon name="error" />
      </span>
      <h1 id="prediction-run-error-title" className={styles.title}>
        {title}
      </h1>
      <p className={styles.description}>{description}</p>
      {message && (
        <p className={styles.details}>
          <span className={styles.detailsLabel}>Model message</span>
          {message}
        </p>
      )}
      {retryError && <p className={styles.retryError}>{retryError}</p>}
      <div className={styles.actions}>
        <Button
          variant="secondary"
          icon={<Icon name="arrow_back" />}
          disabled={isRetrying}
          onClick={onBack}
        >
          Back to Clinical Data
        </Button>
        <Button icon={<Icon name="refresh" />} disabled={isRetrying} onClick={onRetry}>
          {isRetrying ? 'Starting…' : 'Run Analysis Again'}
        </Button>
      </div>
    </section>
  );
}
