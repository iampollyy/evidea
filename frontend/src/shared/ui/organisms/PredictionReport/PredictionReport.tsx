import { useState } from 'react';

import type {
  DiseaseHypothesis,
  EvidenceFactor,
  ExplanationState,
} from '@/shared/types/predictions.types';
import { AlertThresholdBanner } from '@/shared/ui/components/AlertThresholdBanner/AlertThresholdBanner';
import { DemoModeBanner } from '@/shared/ui/components/DemoModeBanner/DemoModeBanner';
import { HypothesisExplanation } from '@/shared/ui/organisms/HypothesisExplanation/HypothesisExplanation';
import { PredictionResults } from '@/shared/ui/organisms/PredictionResults/PredictionResults';
import { isBelowAlertThreshold } from '@/utils/predictions';

export interface PredictionReportProps {
  hypotheses: DiseaseHypothesis[];
  explanations: Record<string, ExplanationState>;
  clinicalFactors: EvidenceFactor[];
  labFactors: EvidenceFactor[];
  factorsError?: string | null;
  isDemo?: boolean;
  onExplanationRetry?: (hypothesisId: string) => void;
  className?: string;
}

const MISSING_EXPLANATION: ExplanationState = {
  status: 'ready',
  explanation: { shap: null, lime: null },
};

export function PredictionReport({
  hypotheses,
  explanations,
  clinicalFactors,
  labFactors,
  factorsError,
  isDemo = false,
  onExplanationRetry,
  className,
}: PredictionReportProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = hypotheses.find((hypothesis) => hypothesis.id === selectedId);
  const banner = isDemo && <DemoModeBanner />;

  if (selected) {
    return (
      <>
        {banner}
        <HypothesisExplanation
          hypothesis={selected}
          explanation={explanations[selected.id] ?? MISSING_EXPLANATION}
          isDemo={isDemo}
          onBack={() => setSelectedId(null)}
          onRetry={onExplanationRetry && (() => onExplanationRetry(selected.id))}
          className={className}
        />
      </>
    );
  }

  return (
    <>
      {banner}
      {isBelowAlertThreshold(hypotheses) && <AlertThresholdBanner />}
      <PredictionResults
        hypotheses={hypotheses}
        clinicalFactors={clinicalFactors}
        labFactors={labFactors}
        factorsError={factorsError}
        isDemo={isDemo}
        onExplain={setSelectedId}
        className={className}
      />
    </>
  );
}
