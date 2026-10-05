import { test, expect } from '@playwright/test';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

test('flat upload, current revision, reanalysis, selected evidence and report warn consistently', async ({
  page,
}) => {
  await page.goto('/workspace');
  const csv =
    'time,ecg\n' +
    Array.from({ length: 2500 }, (_, i) => `${i / 250},0`).join('\n');
  const uploaded = await page.request.post('/api/ecg/upload', {
    multipart: {
      file: {
        name: 'flat-step8.csv',
        mimeType: 'text/csv',
        buffer: Buffer.from(csv),
      },
    },
  });
  expect(uploaded.ok()).toBeTruthy();
  const response = await page.request.post('/api/ecg/analyze', {
    data: {
      upload_id: (await uploaded.json()).upload_id,
      signal_column: 'ecg',
      time_column: 'time',
      time_unit: 's',
      sampling_rate: 250,
      units: 'mV',
    },
  });
  expect(response.ok()).toBeTruthy();
  const record = await response.json();
  await page.goto(`/workspace/${record.id}`);
  const dismiss = page.getByRole('button', { name: 'Dismiss guide' });
  if (await dismiss.isVisible()) await dismiss.click();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(page.getByTestId('validity-notice').first()).toContainText(
    'No measured signal information',
  );
  await expect(page.getByTestId('validity-notice').first()).toContainText(
    'Review required',
  );
  await expect(
    page.getByText('Signal quality: Class 1', { exact: true }),
  ).toHaveCount(0);
  const reanalysis = page.waitForResponse(
    (r) => r.url().endsWith('/quality') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Update quality indicators' }).click();
  const next = (await (await reanalysis).json()).analysis;
  expect(next.revision).not.toBe(record.analysis.revision);
  expect(next.quality.qdb_quality_class).toBeNull();
  const answer = await page.request.post(`/api/ecg/${record.id}/assistant`, {
    data: {
      message: 'Explain signal quality',
      demo_mode: true,
      segment: { start: 1, end: 9 },
    },
  });
  const result = await answer.json();
  expect(result.answer).toContain('Review required');
  expect(JSON.stringify(result.context).length).toBeLessThan(30000);
  await page.goto(`/report/${record.id}`);
  await expect(page.getByTestId('validity-notice')).toContainText(
    'No measured signal information',
  );
  await expect(
    page.getByText('Review required', { exact: false }).first(),
  ).toBeVisible();
  await page.screenshot({
    path: 'test-results/step8-flat-report.png',
    fullPage: true,
  });
});

test('historical reads preserve revision and conversation; explicit reanalysis creates a revision', async ({
  page,
}) => {
  test.skip(
    !process.env.STEP8_E2E_DATA_DIR,
    'Requires the isolated Step 8 test data directory.',
  );
  await page.goto('/workspace');
  const record = await (await page.request.post('/api/ecg/demo')).json();
  await page.request.post(`/api/ecg/${record.id}/assistant`, {
    data: { message: 'Describe these measurements', demo_mode: true },
  });
  const conversation = await (
    await page.request.get(`/api/ecg/${record.id}/conversation`)
  ).json();
  const file = resolve(
    process.env.STEP8_E2E_DATA_DIR!,
    record.id,
    record.analysis.revision + '.json',
  );
  const stored = JSON.parse(readFileSync(file, 'utf8'));
  stored.quality.schema_version = 3;
  const historical = JSON.stringify(stored);
  writeFileSync(file, historical);
  await page.goto(`/workspace/${record.id}`);
  const dismiss = page.getByRole('button', { name: 'Dismiss guide' });
  if (await dismiss.isVisible()) await dismiss.click();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(page.getByTestId('validity-notice').first()).toContainText(
    'Historical analysis — not reassessed',
  );
  expect(
    (await (await page.request.get(`/api/ecg/${record.id}`)).json()).analysis
      .revision,
  ).toBe(record.analysis.revision);
  expect(
    await (await page.request.get(`/api/ecg/${record.id}/conversation`)).json(),
  ).toEqual(conversation);
  expect(readFileSync(file, 'utf8')).toBe(historical);
  await page.goto(`/report/${record.id}`);
  await expect(page.getByTestId('validity-notice')).toContainText(
    'Historical analysis — not reassessed',
  );
  const reanalyzed = await (
    await page.request.post(`/api/ecg/${record.id}/quality`, { data: {} })
  ).json();
  expect(reanalyzed.analysis.revision).not.toBe(record.analysis.revision);
  expect(reanalyzed.analysis.quality.provenance_status).toBe(
    'current_analysis',
  );
  expect(readFileSync(file, 'utf8')).toBe(historical);
});

test('offline review packet zoom and blank export work without source metadata', async ({
  page,
}) => {
  const path = resolve(
    '../backend/research/step8-output/development-diagnostic-v1/R1/index.html',
  );
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(pathToFileURL(path).href);
  await expect(
    page.getByRole('heading', { name: 'Independent ECG review' }),
  ).toBeVisible();
  await page.locator('#start').fill('2');
  await page.locator('#end').fill('4');
  await page.getByRole('button', { name: 'Apply zoom' }).click();
  await expect(page.locator('#scale')).toContainText('2.00–4.00');
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(page.locator('#heading')).toContainText('Case 2');
  const download = page.waitForEvent('download');
  await page
    .getByRole('button', { name: 'Download reviewer responses' })
    .click();
  const file = await (await download).path();
  const exported = JSON.parse(readFileSync(file!, 'utf8'));
  expect(exported.responses).toHaveLength(8);
  expect(
    exported.responses.every((r: { label: string }) => r.label === ''),
  ).toBeTruthy();
  expect(exported.person_id).toBe('');
  expect(await page.locator('body').textContent()).not.toContain(
    'historical_prediction',
  );
  expect(errors).toEqual([]);
  await page.screenshot({
    path: 'test-results/step8-reviewer.png',
    fullPage: true,
  });
});
