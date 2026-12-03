import { expect, test } from '@playwright/test';

import { PATIENT_ID, mockApi } from './mockApi.ts';

test.describe('patient card to diagnostic report', () => {
  test('a clinician runs an analysis from the patient card and reads the demo report', async ({
    page,
  }) => {
    await mockApi(page);
    await page.goto(`/doctor/patients/${PATIENT_ID}/overview`);

    const nav = page.getByRole('navigation', { name: 'Patient profile sections' });
    const diagnosticsTab = nav.getByRole('link', { name: 'Diagnostic Analysis' });
    await expect(diagnosticsTab).toBeInViewport({ ratio: 1 });
    const navBox = await nav.boundingBox();
    const tabBox = await diagnosticsTab.boundingBox();
    expect(navBox && tabBox).toBeTruthy();
    expect(tabBox!.x).toBeGreaterThanOrEqual(navBox!.x);
    expect(tabBox!.x + tabBox!.width).toBeLessThanOrEqual(navBox!.x + navBox!.width);
    expect(await nav.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);

    await diagnosticsTab.click();
    await expect(page).toHaveURL(/\/diagnostics$/);
    await page.getByRole('button', { name: 'Create diagnostic case' }).click();

    const dialog = page.getByRole('dialog', { name: 'Select Clinical Case' });
    await dialog.getByRole('radio').first().check();
    await dialog.getByRole('button', { name: 'Select Clinical Case' }).click();

    await expect(page).toHaveURL(/\/cases\/[^/]+\/review$/);
    await expect(page.getByRole('heading', { name: 'Review Clinical Data' })).toBeVisible();
    await expect(page.getByText('Gowers sign present', { exact: false })).toBeVisible();
    await page.getByRole('button', { name: 'Submit for Analysis' }).click();

    await expect(page).toHaveURL(/\/runs\/[^/]+$/);
    await expect(page.getByRole('heading', { name: 'Multimodal Evidence Fusion' })).toBeVisible({
      timeout: 10_000,
    });

    const demoNote = page.getByRole('note', { name: 'Demo mode' });
    await expect(demoNote).toBeVisible();
    await expect(demoNote).toContainText('no trained model is connected');
    await expect(page.getByText('Transformer', { exact: true })).toHaveCount(0);
    await expect(page.getByText('Gradient Boosting', { exact: true })).toHaveCount(0);
    await expect(page.getByText('weakness', { exact: true })).toBeVisible();

    await page.getByRole('button', { name: /view full explanation/i }).click();
    await expect(
      page.getByRole('heading', { name: 'Why did the model suggest this?' }),
    ).toBeVisible();
    await expect(page.getByText('Demo values ·')).toBeVisible();
    await expect(page.getByText('Creatine kinase = 12000 U/L')).toBeVisible();

    await page.getByRole('radio', { name: 'LIME' }).click();
    await expect(
      page.getByText('LIME weights were not computed for this prediction run.'),
    ).toBeVisible();
  });

  test('an explanation that fails to load is reported as an error, not as missing data', async ({
    page,
  }) => {
    await mockApi(page, { explanationStatus: 503 });
    await page.goto(`/doctor/patients/${PATIENT_ID}/diagnostics`);

    await page.getByRole('button', { name: 'Create diagnostic case' }).click();
    const dialog = page.getByRole('dialog', { name: 'Select Clinical Case' });
    await dialog.getByRole('radio').first().check();
    await dialog.getByRole('button', { name: 'Select Clinical Case' }).click();
    await page.getByRole('button', { name: 'Submit for Analysis' }).click();

    await expect(page.getByRole('heading', { name: 'Multimodal Evidence Fusion' })).toBeVisible({
      timeout: 10_000,
    });
    await expect(page.getByText('No contributing factors')).toHaveCount(0);

    await page.getByRole('button', { name: /view full explanation/i }).click();
    const alert = page.getByRole('alert').filter({ hasText: 'could not be loaded' });
    await expect(alert).toContainText('HTTP 503');
    await expect(alert.getByRole('button', { name: 'Try again' })).toBeVisible();
    await expect(page.getByRole('radiogroup', { name: 'Explanation method' })).toHaveCount(0);
  });
});
