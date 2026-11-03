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

const evidenceRoute = '**/api/ecg/*/quality/evidence?*';

test('missing sample metadata is unavailable rather than indefinitely loading', async ({ page }) => {
  let evidenceRequests = 0;
  await page.route(evidenceRoute, (route) => {
    evidenceRequests += 1;
    return route.abort();
  });
  await page.route('**/api/ecg/*', async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const response = await route.fetch();
    const record = await response.json();
    if (record.analysis) {
      record.analysis.summary.samples = 0;
      if (record.analysis.qualified) record.analysis.qualified.summary.samples = 0;
    }
    await route.fulfill({ response, json: record });
  });
  await demo(page);
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText(/Quality evidence unavailable: Recording revision, sample count/),
  ).toBeVisible();
  expect(evidenceRequests).toBe(0);
});

test('sample coordinates select the correct evidence interval and describe uncertainty', async ({
  page,
}) => {
  const revisions: string[] = [];
  await page.route(evidenceRoute, async (route) => {
    const response = await route.fetch();
    const value = (await response.json()) as QualityEvidence;
    const fs = value.sampling_rate;
    revisions.push(value.revision);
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
        start_sample: fs * 4,
        end_sample: fs * 7,
        status: 'unassessed',
        stage0_status: 'insufficient_evidence',
        analysis_start_sample: fs * 4,
        analysis_end_sample: fs * 7,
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
    page.getByText(/Attempted assessment does not establish/),
  ).toBeVisible();
  await page
    .getByRole('button', {
      name: 'Inspect unassessed window 00:04.00–00:07.00',
    })
    .click();
  await expect(
    page.getByRole('heading', { name: 'Selected segment · 4.00–7.00 s' }),
  ).toBeVisible();
  await expect(
    page.locator('.ecg-plot .shapelayer path').first(),
  ).toBeAttached();
  await expect(page.locator('.quality-score')).not.toContainText('/ 100');
  const priorRevision = revisions.at(-1);
  await page.getByRole('combobox', { name: 'Quality mains frequency' }).click();
  await page.getByRole('option', { name: '50 Hz', exact: true }).click();
  const updated = page.waitForResponse(
    (r) => r.url().endsWith('/quality') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Update quality indicators' }).click();
  expect((await updated).ok()).toBe(true);
  await expect
    .poll(() => revisions.some((revision) => revision !== priorRevision))
    .toBe(true);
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
    page.getByText(/Attempted assessment does not establish/),
  ).toBeVisible();
  mode = 'error';
  await page.reload();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText(/Quality evidence unavailable: Evidence unavailable/),
  ).toBeVisible();
});

// A long-record fixture exercises request bounds and stale responses; it does not
// simulate physiological signal quality and provides no scientific validation.
test('long recording uses bounded viewport requests, refreshes on pan and scopes the report', async ({
  page,
}) => {
  let base: QualityEvidence | null = null;
  let fs = 0;
  let overrideRate = 0;
  let forReport = false;
  const requests: Array<{ start: number; end: number }> = [];
  await page.route('**/api/ecg/*', async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const response = await route.fetch();
    const record = await response.json();
    if (!record.analysis) return route.fulfill({ response, json: record });
    fs = overrideRate || record.analysis.summary.sampling_rate;
    record.analysis.summary.sampling_rate = fs;
    record.analysis.summary.duration = 15000;
    record.analysis.summary.samples = 15000 * fs;
    if (record.analysis.qualified) {
      record.analysis.qualified.summary.sampling_rate = fs;
      record.analysis.qualified.summary.duration = 15000;
      record.analysis.qualified.summary.samples = 15000 * fs;
    }
    if (forReport) record.regions.selected = { start: 10000, end: 10500 };
    await route.fulfill({ json: record });
  });
  await page.route(evidenceRoute, async (route) => {
    const url = new URL(route.request().url());
    const start = Number(url.searchParams.get('start_sample'));
    const end = Number(url.searchParams.get('end_sample'));
    requests.push({ start, end });
    if (!base) base = (await (await route.fetch()).json()) as QualityEvidence;
    const value: QualityEvidence = {
      ...base!,
      sampling_rate: fs,
      start_sample: start,
      end_sample: end,
      windows: [
        {
          start_sample: start,
          end_sample: end,
          analysis_start_sample: start,
          analysis_end_sample: end,
          status: 'unassessed',
          stage0_status: 'insufficient_evidence',
          reasons: [],
          sqis: {},
        },
      ],
      artifacts: [],
      excluded_regions: [],
      coverage: {
        requested_samples: end - start,
        observed_samples: end - start,
        excluded_samples: 0,
        assessed_samples: 0,
      },
    };
    // A delayed response must never overwrite the subsequent viewport.
    if (start === 11000 * fs)
      await new Promise((resolve) => setTimeout(resolve, 800));
    try {
      await route.fulfill({ json: value });
    } catch {
      /* aborted after navigation */
    }
  });
  await demo(page);
  await expect.poll(() => requests.length).toBeGreaterThan(0);
  await expect(
    page.locator('.ecg-plot .scatterlayer .trace').first(),
  ).toBeVisible();
  expect(requests[0]).toEqual({ start: 0, end: 10 * fs + 1 });
  async function viewport(start: number, end: number) {
    await page.locator('.ecg-plot').evaluate(
      (plot, range) => {
        (
          plot as unknown as { emit: (name: string, value: object) => void }
        ).emit('plotly_relayout', {
          'xaxis.range[0]': range[0],
          'xaxis.range[1]': range[1],
        });
      },
      [start, end],
    );
  }
  await viewport(10000, 10500);
  await expect
    .poll(() => requests.some((r) => r.start === 10000 * fs))
    .toBe(true);
  expect(requests.find((r) => r.start === 10000 * fs)?.end).toBe(10300 * fs);
  await expect(
    page.getByText(/Only 10,000.00–10,300.00 seconds of this view/),
  ).toBeVisible();
  await expect(
    page.getByText(/seconds of this view are requested for quality evidence/),
  ).toBeVisible();
  await viewport(11000, 11010);
  await expect
    .poll(() => requests.some((r) => r.start === 11000 * fs))
    .toBe(true);
  await viewport(12000, 12010);
  await expect
    .poll(() => requests.some((r) => r.start === 12000 * fs))
    .toBe(true);
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(page.getByText(/03:20:00/)).toHaveCount(0); // timeLabel uses total minutes
  await expect(
    page
      .getByText(/Requested interval · Channel/)
      .filter({ hasText: /200:00.00–200:10.00/ }),
  ).toBeVisible();
  await page.waitForTimeout(1000);
  await expect(
    page
      .getByText(/Requested interval · Channel/)
      .filter({ hasText: /200:00.00–200:10.00/ }),
  ).toBeVisible();
  const wideRequests = requests.filter(
    (r) => r.start === 10000 * fs && r.end === 10300 * fs,
  ).length;
  await viewport(10000, 10500);
  await expect(
    page.getByText(/Only 10,000.00–10,300.00 seconds of this view/),
  ).toBeVisible();
  expect(
    requests.filter((r) => r.start === 10000 * fs && r.end === 10300 * fs),
  ).toHaveLength(wideRequests);
  await viewport(10000, 10010);
  await expect
    .poll(() =>
      requests.some((r) => r.start === 10000 * fs && r.end === 10010 * fs + 1),
    )
    .toBe(true);
  forReport = true;
  await page.getByRole('tab', { name: 'Report', exact: true }).click();
  await page.getByRole('link', { name: /Open analysis report/ }).click();
  await expect(
    page.getByText(
      /Evidence covers only the selected or representative waveform region/,
    ),
  ).toBeVisible();
  await expect(
    page.getByText(/Only 10,000.00–10,300.00 seconds of the requested region/),
  ).toBeVisible();
  await expect(page.getByText(/50 Hz power ratio: Unavailable/)).toBeVisible();
  const workspaceUrl = page.url().replace('/report/', '/workspace/');
  overrideRate = 10000;
  forReport = false;
  await page.goto(workspaceUrl);
  await expect(
    page.locator('.ecg-plot .scatterlayer .trace').first(),
  ).toBeVisible();
  await viewport(10000, 10500);
  await expect
    .poll(() =>
      requests.some(
        (r) => r.start === 10000 * fs && r.end === 10000 * fs + 500000,
      ),
    )
    .toBe(true);
  await expect(
    page.getByText(/Only 10,000.00–10,050.00 seconds of this view/),
  ).toBeVisible();
});
