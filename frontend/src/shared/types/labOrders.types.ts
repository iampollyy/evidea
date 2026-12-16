export type LabOrderStatus = 'pending' | 'processing' | 'completed' | 'failed';

export interface LabOrderPanel {
  code: string;
  name: string;
}

export interface LabOrder {
  id: string;
  status: LabOrderStatus;
  panels: LabOrderPanel[];
  reportCount: number;
  createdAt: string;
  errorMessage: string | null;
}

export interface LabOrderPoll {
  order: LabOrder;
  retryAfterMs: number;
}

export interface LabOrderSection {
  order: LabOrder | null;
  justCompleted: boolean;
  canOrder: boolean;
  isOrderOpen: boolean;
  isSubmitting: boolean;
  error: string | null;
  onOrder: () => Promise<void>;
}
