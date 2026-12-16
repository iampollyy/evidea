import { HYPOTHESES_DISCLAIMER, WEAK_SIGNAL_COPY } from '@/constants/predictionResults.constants';
import type { DiseaseHypothesis } from '@/shared/types/predictions.types';
import { HypothesisCard } from '@/shared/ui/components/HypothesisCard/HypothesisCard';
import styles from './HypothesesList.module.scss';

export interface HypothesesListProps {
  hypotheses: DiseaseHypothesis[];
  onExplain?: (hypothesisId: string) => void;
  className?: string;
}

export function HypothesesList({ hypotheses, onExplain, className }: HypothesesListProps) {
  const classes = [styles.list, className].filter(Boolean).join(' ');
  const sorted = [...hypotheses].sort((a, b) => a.rank - b.rank);
  const ranked = sorted.filter(({ weakSignal }) => !weakSignal);
  const weak = sorted.filter(({ weakSignal }) => weakSignal);

  const renderItems = (items: DiseaseHypothesis[]) => (
    <ol className={styles.items}>
      {items.map((hypothesis) => (
        <li key={hypothesis.id} className={styles.item}>
          <HypothesisCard
            hypothesis={hypothesis}
            onExplain={onExplain && (() => onExplain(hypothesis.id))}
          />
        </li>
      ))}
    </ol>
  );

  return (
    <section className={classes} aria-labelledby="hypotheses-list-title">
      <header className={styles.header}>
        <h2 id="hypotheses-list-title" className={styles.title}>
          Ranked Diagnostic Hypotheses
        </h2>
        <p className={styles.subtitle}>{HYPOTHESES_DISCLAIMER}</p>
      </header>

      {sorted.length === 0 && (
        <p className={styles.empty}>No diagnostic hypotheses were generated for this case.</p>
      )}
      {ranked.length > 0 && renderItems(ranked)}
      {weak.length > 0 && (
        <section className={styles.weak} aria-labelledby="weak-signal-title">
          <header className={styles.weakHeader}>
            <h3 id="weak-signal-title" className={styles.weakTitle}>
              {WEAK_SIGNAL_COPY.title}
            </h3>
            <p className={styles.weakText}>{WEAK_SIGNAL_COPY.text}</p>
          </header>
          {renderItems(weak)}
        </section>
      )}
    </section>
  );
}
