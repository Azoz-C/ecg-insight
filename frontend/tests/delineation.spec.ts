import { expect, test, type Page } from '@playwright/test';
import type { Recording } from '../types/ecg';
import type {
  DelineationBeat,
  DelineationPoint,
  DelineationResult,
} from '../types/delineation';

function point(sample: number, time: number, value: number): DelineationPoint {
  return {
    sample_index: sample,
    time_s: time,
    amplitudes: {
      raw: value,
      filtered: value,
      baseline: value,
      bandpass: value,
    },
    status: 'complete',
    reason: null,
  };
}

function result(): DelineationResult {
  const landmarks: DelineationBeat['landmarks'] = {
    p_onset: point(440, 1.76, 0.02),
    p_peak: point(465, 1.86, 0.08),
    p_offset: point(485, 1.94, 0.01),
    qrs_onset: point(490, 1.96, -0.04),
    q_peak: point(497, 1.988, -0.12),
    r_peak: point(500, 2, 0.9),
    s_peak: point(505, 2.02, -0.1),
    qrs_offset: point(515, 2.06, 0.01),
    t_onset: point(530, 2.12, 0.02),
    t_peak: point(560, 2.24, 0.2),
    t_offset: point(590, 2.36, 0.01),
  };
  const metric = (value: number) => ({
    value_ms: value,
    status: 'complete' as const,
    reasons: [],
    endpoints: [],
  });
  const beat: DelineationBeat = {
    beat_index: 3,
    sample_index: 500,
    time_s: 2,
    span_id: 'lead-i:0',
    status: 'complete',
    landmarks,
    measurements: {
      pr_ms: metric(80),
      qrs_duration_ms: metric(100),
      qt_ms: metric(400),
      p_duration_ms: metric(180),
    },
  };
  const summary = (median: number) => ({
    median_ms: median,
    qualified_beats: 1,
    unavailable_beats: 0,
    status: { status: 'complete' as const, reasons: [] },
  });
  return {
    schema_version: 1,
    experimental: true,
    clinically_validated: false,
    method: 'NeuroKit2 DWT landmarks with CWT QRS-onset refinement and DWT fallback',
    method_version: '0.3.0',
    channel: 'lead-i',
    sampling_rate: 250,
    sampling_rate_source: 'file_metadata',
    time_mapping: 'time_s = sample_index / sampling_rate',
    region: { start: 0, end: 5, start_sample: 0, end_sample: 1251 },
    coverage: {
      analysis_eligible_fraction: 1,
      excluded_samples: 0,
      requested_samples: 1251,
    },
    status: 'complete',
    reasons: [],
    beat_count: 1,
    beats: [beat],
    region_summary: {
      pr_ms: summary(80),
      qrs_duration_ms: summary(100),
      qt_ms: summary(400),
      p_duration_ms: summary(180),
    },
  };
}

async function loadDemo(page: Page) {
  await page.goto('/');
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/ecg/demo') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Try Sample Recording' }).click();
  await expect(page).toHaveURL(/workspace\/[a-f0-9-]+/);
  await expect(
    page.getByRole('heading', { name: 'ECG signal explorer' }),
  ).toBeVisible();
  return (await (await created).json()) as Recording;
}

test('experimental landmark overlay and interval panel are toggleable', async ({
  page,
}) => {
  const recordPromise = loadDemo(page);
  let delineationRequests = 0;
  await page.route('**/api/ecg/*/delineation?*', async (route) => {
    delineationRequests += 1;
    await route.fulfill({ json: result() });
  });
  const record = await recordPromise;

  await page.getByRole('switch', { name: 'PQRST overlay' }).click();
  await expect(
    page.getByRole('heading', { name: 'Experimental waveform delineation' }),
  ).toBeVisible();
  await expect(
    page.getByText('NeuroKit2 DWT landmarks with CWT QRS-onset refinement and DWT fallback'),
  ).toBeVisible();
  await expect(
    page.getByRole('cell', { name: '80 ms', exact: true }).first(),
  ).toBeVisible();
  await expect(
    page.locator('.ecg-plot .scatterlayer .trace'),
  ).toHaveCount(5);
  expect(delineationRequests).toBe(1);
  await expect(
    page.getByText(/not clinically validated · not used by assistant findings/),
  ).toBeVisible();

  await page.getByRole('switch', { name: 'PQRST overlay' }).click();
  await expect(
    page.getByRole('heading', { name: 'Experimental waveform delineation' }),
  ).toHaveCount(0);
  await expect(
    page.locator('.ecg-plot .scatterlayer .trace'),
  ).toHaveCount(2);
  expect(record.analysis.qualified?.beats.length).toBeGreaterThan(0);
});
