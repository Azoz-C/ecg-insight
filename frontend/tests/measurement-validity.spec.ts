import { test, expect, type Page } from '@playwright/test';

async function upload(page: Page) {
  await page.goto('/workspace');
  const csv =
    'lead_a,lead_b\n' +
    Array.from({ length: 3750 }, (_, i) => {
      const t = i / 250;
      const phase = (((t - 0.7) % 1) + 1) % 1;
      const x =
        Math.exp(-(Math.min(phase, 1 - phase) ** 2) / 0.0004) +
        0.02 * Math.sin(t * 6);
      return `${i >= 1500 && i < 1520 ? '' : x},${x}`;
    }).join('\n');
  const inspected = await page.request.post('/api/ecg/upload', {
    multipart: {
      file: {
        name: 'validity.csv',
        mimeType: 'text/csv',
        buffer: Buffer.from(csv),
      },
    },
  });
  const response = await page.request.post('/api/ecg/analyze', {
    data: {
      upload_id: (await inspected.json()).upload_id,
      signal_column: 'lead_a',
      sampling_rate: 250,
    },
  });
  expect(response.ok()).toBeTruthy();
  return response.json();
}

test('complete coverage uses qualified measurements and preserves original audit', async ({
  page,
}) => {
  await page.goto('/workspace');
  const record = await (await page.request.post('/api/ecg/demo')).json();
  await page.goto(`/workspace/${record.id}`);
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    '100.00%',
  );
  await expect(
    page.locator('.stat').filter({ hasText: 'Average HR' }),
  ).not.toContainText('Partial');
  await page.goto(`/report/${record.id}`);
  await expect(page.getByTestId('data-coverage').last()).toContainText(
    '100.00%',
  );
  await expect(
    page.getByText(
      'Original analysis — audit only; unqualified values may bridge excluded data',
    ),
  ).toBeVisible();
  expect(record.analysis.qualified.rhythm).toEqual(record.analysis.rhythm);
});

test('partial coverage, selection unavailability, assistant evidence and print report', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const record = await upload(page);
  await page.goto(`/workspace/${record.id}`);
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    '99.47%',
  );
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    'interpolated: 20',
  );
  await expect(
    page.locator('.stat').filter({ hasText: 'Average HR' }),
  ).toContainText('Partial');
  await page.getByRole('tab', { name: 'Rhythm', exact: true }).click();
  await expect(
    page.locator('.mini-metric').filter({ hasText: 'RMSSD (RR)' }),
  ).toContainText('Unavailable');
  await expect(
    page.locator('.mini-metric').filter({ hasText: 'RMSSD (RR)' }),
  ).toContainText('disjoint segments not supported');
  await page
    .getByRole('spinbutton', { name: 'Segment start', exact: true })
    .fill('5.95');
  await page
    .getByRole('spinbutton', { name: 'Segment end', exact: true })
    .fill('6.15');
  await page.getByRole('button', { name: 'Select', exact: true }).click();
  const selected = page.locator('.selection-panel');
  await expect(selected.getByTestId('data-coverage')).not.toContainText(
    '99.47%',
  );
  await expect(
    selected.locator('.mini-metric').filter({ hasText: 'Mean RR' }),
  ).toContainText('Unavailable');
  await expect(
    selected.locator('.mini-metric').filter({ hasText: 'Mean RR' }),
  ).not.toContainText('0 ms');
  const answer = await page.request.post(`/api/ecg/${record.id}/assistant`, {
    data: {
      message: 'Explain selected measurements',
      demo_mode: true,
      segment: { start: 5.95, end: 6.15 },
    },
  });
  const context = (await answer.json()).context;
  expect(context.selected_segment.rhythm.mean_rr).toBeNull();
  expect(context.selected_segment.measurement_status.mean_rr.status).toBe(
    'unavailable',
  );
  expect(context.data_coverage.analysis_eligible_fraction).toBeLessThan(1);
  await page.goto(`/report/${record.id}`);
  await expect(page.getByTestId('data-coverage').last()).toContainText(
    '99.47%',
  );
  await expect(
    page.locator('.mini-metric').filter({ hasText: 'Mean HR' }),
  ).toContainText('Partial');
  await expect(
    page.locator('.mini-metric').filter({ hasText: 'RMSSD (RR)' }),
  ).toContainText('Unavailable');
  await expect(
    page.getByRole('cell', { name: /disjoint_segments_not_supported/ }).first(),
  ).toBeVisible();
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    '60.00%',
  );
  await page.emulateMedia({ media: 'print' });
  await expect(page.getByTestId('data-coverage').last()).toBeVisible();
  await expect(
    page.locator('.report .scatterlayer .trace').first(),
  ).toBeVisible();
  await page.pdf({
    path: 'test-results/priority1-partial-report.pdf',
    format: 'A4',
  });
  await page.screenshot({
    path: 'test-results/priority1-partial-report.png',
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test('channel reconfiguration replaces validity and old selected context', async ({
  page,
}) => {
  const record = await upload(page);
  await page.request.post(`/api/ecg/${record.id}/segment/analyze`, {
    data: { start: 5.95, end: 6.15 },
  });
  const changed = await page.request.post(`/api/ecg/${record.id}/configure`, {
    data: { signal_column: 'lead_b', sampling_rate: 250, units: 'mV' },
  });
  const updated = await changed.json();
  expect(updated.analysis.qualified.coverage.channel).toBe('lead_b');
  expect(updated.analysis.qualified.coverage.analysis_eligible_fraction).toBe(
    1,
  );
  expect(updated.regions).toEqual({});
  await page.goto(`/workspace/${record.id}`);
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    'lead_b',
  );
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    '100.00%',
  );
  await expect(page.locator('.selection-panel')).toHaveCount(0);
  await expect(
    page.locator('.stat').filter({ hasText: 'Average HR' }),
  ).not.toContainText('Partial');
});

test('unknown historical validity never displays original HR as primary', async ({
  page,
}) => {
  await page.goto('/workspace');
  const record = await (await page.request.post('/api/ecg/demo')).json();
  const q = record.analysis.qualified;
  q.summary = {
    ...q.summary,
    mean_hr: null,
    mean_rr: null,
    min_hr: null,
    max_hr: null,
    beats: null,
    flags: null,
  };
  q.coverage.analysis_eligible_fraction = null;
  q.coverage.provenance = 'legacy_unknown';
  for (const key of [
    'mean_hr',
    'mean_rr',
    'median_hr',
    'min_hr',
    'max_hr',
    'median_rr',
    'sdrr',
    'rmssd',
    'cv',
  ])
    q.rhythm[key] = null;
  q.beats = [];
  q.events = [];
  for (const key in q.measurement_status)
    q.measurement_status[key] = {
      status: 'unavailable',
      reasons: ['legacy_validity_unknown'],
    };
  await page.route(`**/api/ecg/${record.id}`, (route) =>
    route.fulfill({ json: record }),
  );
  await page.goto(`/workspace/${record.id}`);
  await expect(page.getByTestId('data-coverage').first()).toContainText(
    'Unknown',
  );
  await expect(
    page.locator('.stat').filter({ hasText: 'Average HR' }),
  ).toContainText('Unavailable');
  await page.goto(`/report/${record.id}`);
  await expect(
    page.locator('.mini-metric').filter({ hasText: 'Mean HR' }),
  ).toContainText('Unavailable');
  await expect(
    page.locator('.mini-metric').filter({ hasText: 'Mean HR' }),
  ).not.toContainText('0.0');
});
