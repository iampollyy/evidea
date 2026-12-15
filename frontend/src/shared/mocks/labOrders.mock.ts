import type { LabOrder, LabOrderSection } from '@/shared/types/labOrders.types';

export const labOrderMock: LabOrder = {
  id: 'order-0001',
  status: 'processing',
  panels: [
    { code: 'CBC', name: 'Complete blood count' },
    { code: 'DIFF', name: 'White blood cell differential' },
    { code: 'CHEM', name: 'Blood chemistry' },
  ],
  reportCount: 0,
  createdAt: '2026-12-15T09:00:00Z',
  errorMessage: null,
};

export const labOrderSectionMock: LabOrderSection = {
  order: null,
  justCompleted: false,
  canOrder: true,
  isOrderOpen: false,
  isSubmitting: false,
  error: null,
  onOrder: async () => undefined,
};
