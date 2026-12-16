import { useEffect, useEffectEvent, useState } from 'react';

import { createLabOrder, getLabOrder, listPatientLabOrders } from '@/api/labOrders';
import { LAB_ORDER_POLL_MS, OPEN_LAB_ORDER_STATUSES } from '@/constants/labOrders.constants';
import type { LabOrder, LabOrderSection } from '@/shared/types/labOrders.types';
import { getErrorMessage } from '@/utils/getErrorMessage';
import { ApiError } from '@/utils/http';

interface TrackedOrder {
  order: LabOrder;
  retryAfterMs: number;
  tick: number;
}

function isOpen(order: LabOrder | null | undefined) {
  return !!order && OPEN_LAB_ORDER_STATUSES.includes(order.status);
}

export function usePatientLabOrders(
  patientId: string,
  canOrder: boolean,
  onResultsReceived: () => void,
): LabOrderSection {
  const [tracked, setTracked] = useState<TrackedOrder | null>(null);
  const [justCompleted, setJustCompleted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const notifyResults = useEffectEvent(onResultsReceived);

  useEffect(() => {
    const controller = new AbortController();
    listPatientLabOrders(patientId, controller.signal)
      .then(([latest]) => {
        if (controller.signal.aborted) return;
        setTracked(latest ? { order: latest, retryAfterMs: LAB_ORDER_POLL_MS, tick: 0 } : null);
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError(getErrorMessage(reason));
      });
    return () => controller.abort();
  }, [patientId, reloadKey]);

  const orderId = tracked?.order.id;
  const status = tracked?.order.status;
  const delay = tracked?.retryAfterMs ?? LAB_ORDER_POLL_MS;
  const tick = tracked?.tick ?? 0;

  useEffect(() => {
    if (!orderId || !status || !OPEN_LAB_ORDER_STATUSES.includes(status)) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      getLabOrder(orderId, controller.signal)
        .then(({ order, retryAfterMs }) => {
          if (controller.signal.aborted) return;
          setTracked({ order, retryAfterMs, tick: tick + 1 });
          setError(null);
          if (order.status === 'completed') {
            setJustCompleted(true);
            notifyResults();
          }
        })
        .catch((reason: unknown) => {
          if (!controller.signal.aborted) setError(getErrorMessage(reason));
        });
    }, delay);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [orderId, status, delay, tick]);

  const order = async () => {
    setIsSubmitting(true);
    setError(null);
    try {
      const created = await createLabOrder(patientId);
      setTracked({ ...created, tick: 0 });
      setJustCompleted(false);
    } catch (reason) {
      setError(getErrorMessage(reason));
      if (reason instanceof ApiError && reason.code === 'LAB_ORDER_IN_PROGRESS') {
        setReloadKey((key) => key + 1);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const current = tracked?.order ?? null;

  return {
    order: current,
    justCompleted,
    canOrder,
    isOrderOpen: isOpen(current),
    isSubmitting,
    error,
    onOrder: order,
  };
}
