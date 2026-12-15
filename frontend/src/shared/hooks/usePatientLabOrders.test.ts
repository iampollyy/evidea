import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { createLabOrder, getLabOrder, listPatientLabOrders } from '@/api/labOrders';
import { labOrderMock } from '@/shared/mocks/labOrders.mock';
import type { LabOrder } from '@/shared/types/labOrders.types';
import { ApiError } from '@/utils/http';
import { usePatientLabOrders } from './usePatientLabOrders';

vi.mock('@/api/labOrders', () => ({
  createLabOrder: vi.fn(),
  getLabOrder: vi.fn(),
  listPatientLabOrders: vi.fn(),
}));

const pending: LabOrder = { ...labOrderMock, status: 'pending' };
const completed: LabOrder = { ...labOrderMock, status: 'completed', reportCount: 3 };

describe('usePatientLabOrders', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it('polls an ordered panel set until the lab returns results', async () => {
    vi.mocked(listPatientLabOrders).mockResolvedValue([]);
    vi.mocked(createLabOrder).mockResolvedValue({ order: pending, retryAfterMs: 1000 });
    vi.mocked(getLabOrder)
      .mockResolvedValueOnce({ order: labOrderMock, retryAfterMs: 1000 })
      .mockResolvedValueOnce({ order: completed, retryAfterMs: 1000 });
    const onResults = vi.fn();
    const { result } = renderHook(() => usePatientLabOrders('patient-1', true, onResults));
    await waitFor(() => expect(listPatientLabOrders).toHaveBeenCalled());

    await act(() => result.current.onOrder());
    expect(result.current.isOrderOpen).toBe(true);
    expect(createLabOrder).toHaveBeenCalledWith('patient-1');

    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(result.current.order?.status).toBe('processing');
    await act(() => vi.advanceTimersByTimeAsync(1000));

    expect(result.current.order?.status).toBe('completed');
    expect(result.current.justCompleted).toBe(true);
    expect(result.current.isOrderOpen).toBe(false);
    expect(onResults).toHaveBeenCalledOnce();
    expect(getLabOrder).toHaveBeenCalledTimes(2);
  });

  it('resumes polling an order that was still open when the page opened', async () => {
    vi.mocked(listPatientLabOrders).mockResolvedValue([pending]);
    vi.mocked(getLabOrder).mockResolvedValue({ order: completed, retryAfterMs: 1000 });
    const onResults = vi.fn();
    const { result } = renderHook(() => usePatientLabOrders('patient-1', true, onResults));

    await waitFor(() => expect(result.current.isOrderOpen).toBe(true));
    await act(() => vi.advanceTimersByTimeAsync(2000));

    expect(result.current.order?.status).toBe('completed');
    expect(onResults).toHaveBeenCalledOnce();
  });

  it('shows the error when ordering fails and reloads an order that is already open', async () => {
    vi.mocked(listPatientLabOrders).mockResolvedValueOnce([]).mockResolvedValueOnce([pending]);
    vi.mocked(createLabOrder).mockRejectedValue(
      new ApiError(
        409,
        'A lab order for this patient is already in progress.',
        'LAB_ORDER_IN_PROGRESS',
        {},
      ),
    );
    const { result } = renderHook(() => usePatientLabOrders('patient-1', true, vi.fn()));
    await waitFor(() => expect(listPatientLabOrders).toHaveBeenCalledOnce());

    await act(() => result.current.onOrder());

    expect(result.current.error).toBe('A lab order for this patient is already in progress.');
    await waitFor(() => expect(result.current.order?.id).toBe(pending.id));
    expect(result.current.isOrderOpen).toBe(true);
  });
});
