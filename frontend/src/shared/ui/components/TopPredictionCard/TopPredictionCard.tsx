import { ALERT_THRESHOLD_LABELS, WEAK_SIGNAL_COPY } from '@/constants/predictionResults.constants';
import type { DiseaseHypothesis } from '@/shared/types/predictions.types';
import { formatScore } from '@/utils/predictions';
import styles from './TopPredictionCard.module.scss';

export interface TopPredictionCardProps {
  hypothesis: DiseaseHypothesis;
  isDemo?: boolean;
  className?: string;
}

export function TopPredictionCard({ hypothesis, isDemo, className }: TopPredictionCardProps) {
  const classes = [styles.card, className].filter(Boolean).join(' ');

  return (
    <article className={classes}>
      <p className={styles.label}>Combined Prediction</p>
      <h3 className={styles.name}>{hypothesis.disease.name}</h3>
      <p className={styles.score}>{formatScore(hypothesis.score)}</p>
      <p className={styles.caption}>
        {hypothesis.aboveThreshold === false
          ? ALERT_THRESHOLD_LABELS.topCaption
          : hypothesis.weakSignal
            ? WEAK_SIGNAL_COPY.topCaption
            : isDemo
              ? 'Demo model score'
              : 'Ensemble model score'}
      </p>
    </article>
  );
}
