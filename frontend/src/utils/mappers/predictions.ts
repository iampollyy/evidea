import { EVIDENCE_FACTORS_LIMIT } from '@/constants/predictionResults.constants';
import type {
  EvidenceFactor,
  EvidenceSource,
  ExplanationRecord,
  FeatureContribution,
  HypothesisExplanation,
} from '@/shared/types/predictions.types';
import { formatLabValue } from './labReports';

function toContributions(record: ExplanationRecord | undefined): FeatureContribution[] | null {
  if (!record) return null;
  return [
    ...record.textFeatures.map(({ token, shapValue }) => ({
      id: `clinical:${token}`,
      label: token,
      source: 'clinical' as const,
      value: shapValue,
    })),
    ...record.labFeatures.map(({ analyte, value, unit, shapValue }) => ({
      id: `laboratory:${analyte}`,
      label: `${analyte} = ${formatLabValue(value, unit)}`,
      source: 'laboratory' as const,
      value: shapValue,
    })),
  ];
}

export function toHypothesisExplanation(records: ExplanationRecord[]): HypothesisExplanation {
  return {
    shap: toContributions(records.find(({ method }) => method === 'shap')),
    lime: toContributions(records.find(({ method }) => method === 'lime')),
  };
}

export function toEvidenceFactors(
  explanation: HypothesisExplanation | undefined,
  source: EvidenceSource,
): EvidenceFactor[] {
  return (explanation?.shap ?? [])
    .filter((contribution) => contribution.source === source)
    .sort((a, b) => b.value - a.value)
    .slice(0, EVIDENCE_FACTORS_LIMIT)
    .map(({ label, value }) => ({ label, contribution: value }));
}
