import { expect, test, type Page } from '@playwright/test';
import type { QualityEvidence } from '../types/ecg';

async function demo(page: Page) {
  await page.goto('/');
  await page.getByRole('button', { name: 'Try Sample Recording' }).click();
  await expect(page).toHaveURL(/workspace\/[a-f0-9-]+/);
  await expect(
    page.getByRole('heading', { name: 'ECG signal explorer' }),
  ).toBeVisible();
  const guide = page.getByRole('button', { name: 'Dismiss guide' });
  if (await guide.isVisible()) await guide.click();
}

const evidenceRoute = '**/api/ecg/*/quality/evidence';

test('sample coordinates select the correct evidence interval and describe uncertainty', async ({
  page,
}) => {
  await page.route(evidenceRoute, async (route) => {
    const response = await route.fetch();
    const value = (await response.json()) as QualityEvidence;
    const fs = value.sampling_rate;
    value.artifacts = [
      {
        category: 'flatline',
        status: 'observed',
        start_sample: fs * 2,
        end_sample: fs * 3,
        evidence: 'Observed plateau fixture.',
        method: 'fixture',
        limitations: ['Cause unknown.'],
      },
    ];
    value.windows = [
      {
        start_sample: fs * 10,
        end_sample: fs * 20,
        status: 'unassessed',
        stage0_status: 'insufficient_evidence',
        analysis_start_sample: fs * 10,
        analysis_end_sample: fs * 20,
        reasons: ['fixture_uncertain'],
        sqis: {},
      },
    ];
    await route.fulfill({ json: value });
  });
  await demo(page);
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(page.getByText(/Observed plateau fixture/)).toBeVisible();
  await expect(page.getByText(/00:02.00–00:03.00/)).toBeVisible();
  await expect(
    page.getByText(/Assessment indicates descriptive features were computed/),
  ).toBeVisible();
  await page
    .getByRole('button', {
      name: 'Inspect unassessed window 00:10.00–00:20.00',
    })
    .click();
  await expect(
    page.getByRole('heading', { name: 'Selected segment · 10.00–20.00 s' }),
  ).toBeVisible();
  await expect(
    page.locator('.ecg-plot .shapelayer path').first(),
  ).toBeAttached();
  await expect(page.locator('.quality-score')).not.toContainText('/ 100');
});

test('stale evidence and service failure are unavailable, not clean', async ({
  page,
}) => {
  let mode: 'revision' | 'channel' | 'fresh' | 'error' = 'revision';
  await page.route(evidenceRoute, async (route) => {
    if (mode === 'error')
      return route.fulfill({
        status: 503,
        json: { detail: 'Evidence unavailable' },
      });
    const response = await route.fetch();
    const value = (await response.json()) as QualityEvidence;
    if (mode === 'revision') value.revision = 'stale-revision';
    if (mode === 'channel') value.channel = 'wrong-channel';
    await route.fulfill({ json: value });
  });
  await demo(page);
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText(
      /Quality evidence unavailable: Quality evidence does not match/,
    ),
  ).toBeVisible();
  mode = 'channel';
  await page.reload();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText(
      /Quality evidence unavailable: Quality evidence does not match/,
    ),
  ).toBeVisible();
  mode = 'fresh';
  await page.reload();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText(/Assessment indicates descriptive features were computed/),
  ).toBeVisible();
  mode = 'error';
  await page.reload();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText(/Quality evidence unavailable: Evidence unavailable/),
  ).toBeVisible();
});
