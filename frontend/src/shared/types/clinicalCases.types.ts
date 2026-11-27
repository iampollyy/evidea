export type ClinicalCaseStatus = 'analyzed' | 'inProgress' | 'failed' | 'notAnalyzed';

export interface ClinicalCaseOption {
  id: string;
  patientCode: string;
  caseCode: string;
  updatedAt: string;
  hasHistory: boolean;
  labTestsCount: number;
  status: ClinicalCaseStatus;
}
