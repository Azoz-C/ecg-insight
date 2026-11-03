import { expect, test } from '@playwright/test';

test('waveform legend follows unavailable and available quality evidence', async ({ page }) => {
  let unavailable = true;
  await page.route('**/api/ecg/*/quality/evidence?*', async (route) => {
    if (unavailable) {
      await route.fulfill({ status: 503, json: { detail: 'Fixture unavailable' } });
    } else {
      await route.continue();
    }
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Try Sample Recording' }).click();
  await expect(page.getByRole('heading', { name: 'ECG signal explorer' })).toBeVisible();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(page.getByText(/Quality evidence unavailable: Fixture unavailable/)).toBeVisible();
  await expect(page.getByText('Quality evidence is loading or unavailable; no evidence strip is displayed.', { exact: true })).toBeVisible();
  await expect(page.getByText(/Bottom strip: descriptive assessment attempted/)).toHaveCount(0);

  unavailable = false;
  await page.reload();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(page.getByText(/Assessment indicates|Attempted assessment does not establish/)).toBeVisible();
  await expect(page.getByText(/Bottom strip: descriptive assessment attempted/)).toBeVisible();
  await expect(page.getByText('Quality evidence is loading or unavailable; no evidence strip is displayed.', { exact: true })).toHaveCount(0);
});
