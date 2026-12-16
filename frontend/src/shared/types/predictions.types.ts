import type { LabValue } from './cases.types';

export type RunStatus = 'pending' | 'processing' | 'completed' | 'failed' | 'unsupported';

export type CaseSubmissionStage = 'submitting' | Extract<RunStatus, 'pending' | 'processing'>;

export type ProgressStepStatus = 'done' | 'active' | 'upcoming';

export interface Disease {
  id: string;
  orphaCode: string;
  name: string;
  icdCode: string | null;
  inheritanceType: string | null;
}

export interface DiseaseHypothesis {
  id: string;
  rank: number;
  score: number;
  alertThreshold: number | null;
  aboveThreshold: boolean | null;
  weakSignal: boolean;
  disease: Disease;
}

export type HypothesisTone = 'primary' | 'secondary' | 'muted';

export type EvidenceSource = 'clinical' | 'laboratory';

export interface EvidenceFactor {
  label: string;
  contribution: number;
}

export type ExplanationMethod = 'shap' | 'lime';

export type ContributionDirection = 'positive' | 'negative';

export interface FeatureContribution {
  id: string;
  label: string;
  source: EvidenceSource;
  value: number;
}

export type HypothesisExplanation = Record<ExplanationMethod, FeatureContribution[] | null>;

export type ExplanationState =
  { status: 'ready'; explanation: HypothesisExplanation } | { status: 'error'; message: string };

export interface PredictionModel {
  name: string;
  version: string;
}

export type RunOutcome = Extract<RunStatus, 'failed' | 'unsupported'>;

export interface PredictionRun {
  id: string;
  caseId: string;
  status: RunStatus;
  errorMessage: string | null;
  model: PredictionModel;
  hypotheses: DiseaseHypothesis[];
}

export interface PredictionRunPoll {
  run: PredictionRun;
  retryAfterMs: number;
}

export interface ExplanationRecord {
  method: ExplanationMethod;
  isDemo: boolean;
  textFeatures: { token: string; shapValue: number }[];
  labFeatures: {
    analyte: string;
    value: LabValue | null;
    unit: string | null;
    shapValue: number;
  }[];
}

export interface LoadedPredictionRun {
  key: number;
  patientName: string;
  run: PredictionRun | null;
  explanations: Record<string, ExplanationState>;
  isDemo: boolean;
  error: string | null;
}

export interface PredictionRunData {
  patientName: string;
  run: PredictionRun | null;
  explanations: Record<string, ExplanationState>;
  isDemo: boolean;
  clinicalFactors: EvidenceFactor[];
  labFactors: EvidenceFactor[];
  factorsError: string | null;
  isLoading: boolean;
  error: string | null;
  isRetrying: boolean;
  retryError: string | null;
  onReload: () => void;
  onRerun: () => void;
  onExplanationRetry: (hypothesisId: string) => void;
}

export interface PredictionRunPageProps {
  patientId: string;
  runId: string;
  onBack: () => void;
  onRunCreated: (runId: string) => void;
}
