import { LAB_REPORT_CATEGORY } from '@/constants/labResults.constants';
import { LAB_ORDER_PENDING_SUMMARY } from '@/constants/labOrders.constants';
import type { LabOrder } from '@/shared/types/labOrders.types';
import type { LabResult } from '@/shared/types/labResults.types';
import { toIsoDate } from '@/utils/date';

export function toPendingLabResults(order: LabOrder | null): LabResult[] {
  if (!order || (order.status !== 'pending' && order.status !== 'processing')) return [];
  const summary = LAB_ORDER_PENDING_SUMMARY[order.status];
  return order.panels.map((panel) => ({
    id: `${order.id}:${panel.code}`,
    name: panel.name,
    category: LAB_REPORT_CATEGORY,
    date: toIsoDate(new Date(order.createdAt)),
    status: 'pending',
    summary,
  }));
}
