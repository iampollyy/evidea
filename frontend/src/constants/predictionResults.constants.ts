import type {
  ContributionDirection,
  EvidenceSource,
  ExplanationMethod,
} from '@/shared/types/predictions.types';

export const EVIDENCE_SOURCES: Record<EvidenceSource, { title: string; model: string }> = {
  clinical: { title: 'Clinical Narrative', model: 'Transformer' },
  laboratory: { title: 'Laboratory Biomarkers', model: 'Gradient Boosting' },
};

export const DEMO_MODEL_LABEL = 'Demo model';

export const DEMO_MODE_NOTICE = {
  title: 'Demo mode — no trained model is connected.',
  text: 'Scores and SHAP values below come from a deterministic demonstration stub, not from the Transformer or Gradient Boosting models. LIME weights are not computed in this mode. Do not use these results for clinical decisions.',
};

export const ALERT_THRESHOLD_NOTICE = {
  title: 'No disease reached the alert threshold.',
  text: 'Every score is below the threshold this model was validated at, so the model does not point to any of the rare diseases it covers. The ranking below is for reference only.',
};

export const ALERT_THRESHOLD_LABELS = {
  above: (threshold: string) => `Above alert threshold (${threshold})`,
  below: (threshold: string) => `Below alert threshold (${threshold})`,
  topCaption: 'Below the alert threshold',
};

export const WEAK_SIGNAL_COPY = {
  badge: 'Weak signal',
  title: 'Weak signal',
  text: 'The model ranks these diseases, but it separates them poorly on validation data (ROC AUC below 0.75), so they never raise an alert.',
  topCaption: 'Weak signal, no alert threshold',
};

export const EXPLANATION_LOAD_ERROR = 'The explanation for this hypothesis could not be loaded.';

export const HYPOTHESES_DISCLAIMER =
  'AI-assisted differential diagnosis · Scores indicate model confidence, not clinical probability';

export const CLINICAL_DECISION_NOTICE = {
  title: 'AI-generated clinical decision support.',
  text: 'These results are hypotheses, not diagnoses. The physician is responsible for all clinical decisions.',
};

export const SOURCE_TAGS: Record<EvidenceSource, { short: string; full: string }> = {
  clinical: { short: 'Clin', full: 'Clinical feature' },
  laboratory: { short: 'Lab', full: 'Laboratory feature' },
};

export const EXPLANATION_METHODS: Record<
  ExplanationMethod,
  { label: string; title: string; description: string; missing: string }
> = {
  shap: {
    label: 'SHAP',
    title: 'SHAP values',
    missing: 'SHAP values were not computed for this prediction run.',
    description:
      'positive contributions push toward this diagnosis; negative contributions push away',
  },
  lime: {
    label: 'LIME',
    title: 'LIME weights',
    missing: 'LIME weights were not computed for this prediction run.',
    description:
      'local surrogate model fitted around this case; weights show how each feature moved the score',
  },
};

export const CONTRIBUTION_LEGEND: Record<ContributionDirection, string> = {
  positive: 'Supports this diagnosis',
  negative: 'Argues against this diagnosis',
};

export const EVIDENCE_FACTORS_LIMIT = 3;
