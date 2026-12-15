import { expect, test } from '@playwright/test';

import { PATIENT_ID, mockApi } from './mockApi.ts';

test.describe('lab order from the patient profile', () => {
  test('a clinician orders lab tests and sees the results arrive', async ({ page }) => {
    let orders = 0;
    await mockApi(page, { onLabOrder: () => (orders += 1) });
    await page.goto(`/doctor/patients/${PATIENT_ID}/laboratory-tests`);

    await expect(page.getByText('No laboratory results yet.')).toBeVisible();
    await page.getByRole('button', { name: 'Order Lab Tests' }).click();

    await expect(page.getByRole('dialog')).toHaveCount(0);
    expect(orders).toBe(1);
    await expect(
      page.getByRole('status').filter({ hasText: 'Lab order in progress' }),
    ).toBeVisible();
    await expect(page.getByText('Urinalysis')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Order Lab Tests' })).toBeDisabled();

    await expect(
      page.getByText('Results received from the laboratory. 3 reports added.'),
    ).toBeVisible({
      timeout: 10_000,
    });
    await expect(page.getByText('HGB 14.2 g/dL')).toBeVisible();
    await expect(page.getByText('Urinalysis')).toBeHidden();
    await expect(page.getByRole('button', { name: 'Order Lab Tests' })).toBeEnabled();
  });
});
