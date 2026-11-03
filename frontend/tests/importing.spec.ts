import { test, expect, type Page } from '@playwright/test';

async function upload(page: Page, rows: string[], name = 'multichannel.csv') {
  await page.goto('/workspace');
  await page.getByLabel('ECG file', { exact: true }).setInputFiles({
    name,
    mimeType: 'text/csv',
    buffer: Buffer.from(rows.join('\n')),
  });
  await expect(
    page.getByRole('heading', { name: 'Configure Recording' }),
  ).toBeVisible();
}
async function choice(page: Page, label: string, option: string) {
  await page.getByRole('combobox', { name: label, exact: true }).click();
  await page.getByRole('option', { name: option, exact: true }).click();
}
async function settings(page: Page) {
  await page
    .getByRole('button', { name: 'Recording Settings', exact: true })
    .click();
  await expect(
    page.getByRole('button', { name: 'Confirm & Reanalyze' }),
  ).toBeVisible();
}

test('RRest regression: explicit channel, 500 Hz, unknown amplitude, previews and persisted reconfiguration', async ({
  page,
}) => {
  // Three full analyses of 105k samples plus source inspections can exceed the
  // suite default under concurrent browser/CPU load; assertions remain unchanged.
  test.setTimeout(180_000);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (e) => {
    if (e.type() === 'error') errors.push(e.text());
  });
  const rows: string[] = [];
  for (let i = 0; i < 104999; i++) {
    const t = i / 500;
    const ppg = 0.5 + 0.25 * Math.sin(2 * Math.PI * 1.2 * t);
    const ecg = Math.exp(-0.5 * ((((t + 0.4) % (1 / 1.2)) - 0.4) / 0.012) ** 2);
    rows.push(`${ppg},${ecg}`);
  }
  await upload(page, rows, 'rrest-like.csv');
  await expect(
    page.getByRole('combobox', { name: 'ECG channel', exact: true }),
  ).toContainText('Select ECG channel');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('');
  await expect(
    page.getByRole('combobox', { name: 'Amplitude units' }),
  ).toContainText('Unknown');
  await expect(
    page.getByRole('button', { name: 'Analyze ECG', exact: true }),
  ).toBeDisabled();
  await expect(page.locator('.channel-preview svg')).toHaveCount(2);
  await page
    .getByRole('button', { name: 'Select Column 2', exact: true })
    .click();
  await expect(
    page.getByRole('button', { name: 'Select Column 2', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');
  await expect(
    page.getByRole('button', { name: 'Analyze ECG', exact: true }),
  ).toBeDisabled();
  await page
    .getByRole('spinbutton', { name: 'Sampling frequency' })
    .fill('500');
  await expect(page.locator('.import-summary')).toContainText('210.0 s');
  await expect(page.locator('.channel-preview').first()).toContainText(
    'seconds',
  );
  await page.screenshot({
    path: 'test-results/import-rrest.png',
    fullPage: true,
  });
  const initialEvidence = page.waitForResponse(
    (r) =>
      r.url().includes('/quality/evidence?') && r.request().method() === 'GET',
  );
  const analyzed = page.waitForResponse(
    (r) =>
      r.url().endsWith('/api/ecg/analyze') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Analyze ECG', exact: true }).click();
  const response = await analyzed;
  expect(response.request().postDataJSON()).toMatchObject({
    signal_column: 'Column 2',
    sampling_rate: 500,
    units: 'Unknown',
    time_column: null,
  });
  const initial = await response.json();
  const initialQuality = await (await initialEvidence).json();
  expect(initialQuality.channel).toBe('Column 2');
  expect(initialQuality.revision).toBe(initial.analysis.revision);
  await expect(
    page.getByRole('heading', { name: 'ECG signal explorer' }),
  ).toBeVisible();
  await expect(page.locator('.ecg-plot .ytitle')).toContainText('Amplitude');
  await expect(
    page.locator('.stat').filter({ hasText: 'Duration' }),
  ).toContainText('210.00');
  await expect(
    page.locator('.stat').filter({ hasText: 'Sampling rate' }),
  ).toContainText('500');

  await settings(page);
  await expect(
    page.getByRole('combobox', { name: 'ECG channel', exact: true }),
  ).toContainText('Column 2');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('500');
  await page
    .getByRole('spinbutton', { name: 'Sampling frequency' })
    .fill('250');
  await expect(page.locator('.import-summary')).toContainText('420.0 s');
  const changed = page.waitForResponse(
    (r) => r.url().endsWith('/configure') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Confirm & Reanalyze' }).click();
  const revised = await (await changed).json();
  expect(revised.analysis.summary.sampling_rate).toBe(250);
  expect(revised.analysis.summary.duration).toBeCloseTo(419.996);
  expect(revised.analysis.revision).not.toBe(initial.analysis.revision);
  expect(revised.analysis.debug.coefficients).not.toEqual(
    initial.analysis.debug.coefficients,
  );
  await expect(
    page.locator('.stat').filter({ hasText: 'Sampling rate' }),
  ).toContainText('250');
  await settings(page);
  await page
    .getByRole('button', { name: 'Select Column 1', exact: true })
    .click();
  const swappedEvidence = page.waitForResponse(
    (r) =>
      r.url().includes('/quality/evidence?') && r.request().method() === 'GET',
  );
  const swapped = page.waitForResponse(
    (r) => r.url().endsWith('/configure') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Confirm & Reanalyze' }).click();
  const final = await (await swapped).json();
  expect(final.import_configuration.selected_signal_column).toBe('Column 1');
  const finalQuality = await (await swappedEvidence).json();
  expect(finalQuality.channel).toBe('Column 1');
  expect(finalQuality.revision).toBe(final.analysis.revision);
  expect(finalQuality.revision).not.toBe(initialQuality.revision);
  const raw = await (
    await page.request.get(
      `/api/ecg/${final.id}/signal?start=0&end=1&max_points=20000`,
    )
  ).json();
  expect(raw.raw[0]).toBeCloseTo(0.5);
  await page.reload();
  await settings(page);
  await expect(
    page.getByRole('combobox', { name: 'ECG channel', exact: true }),
  ).toContainText('Column 1');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('250');
  expect(errors).toEqual([]);
});

test('timestamp detection follows selected time column and confirmed time units', async ({
  page,
}) => {
  const rows = ['time_ms,time_us,lead1,lead2'];
  for (let i = 0; i < 5000; i++)
    rows.push(`${i * 2},${i * 2000},${Math.sin(i / 50)},${Math.cos(i / 40)}`);
  await upload(page, rows);
  // Multiple timestamp candidates require an explicit choice.
  await choice(page, 'Time column', 'time_ms');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('500');
  await page.getByRole('button', { name: 'Select lead2', exact: true }).click();
  await expect(
    page.getByRole('button', { name: 'Analyze ECG', exact: true }),
  ).toBeEnabled();
  await choice(page, 'Time units', 'Seconds');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('0.5');
  await expect(
    page.getByRole('button', { name: 'Analyze ECG', exact: true }),
  ).toBeDisabled();
  await choice(page, 'Time column', 'time_us');
  await expect(
    page.getByRole('combobox', { name: 'Time units' }),
  ).toContainText('Microseconds');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('500');
  await expect(page.locator('.import-summary')).toContainText('10.0 s');
  await page.getByRole('button', { name: 'Select lead1', exact: true }).click();
  await expect(
    page.getByRole('combobox', { name: 'ECG channel', exact: true }),
  ).toContainText('lead1');
});

test('irregular and duplicate timestamps are visible and block analysis', async ({
  page,
}) => {
  const rows = ['timestamp,ECG'];
  for (let i = 0; i < 3000; i++)
    rows.push(`${i === 500 ? (i - 1) / 500 : i / 500},${Math.sin(i / 50)}`);
  await upload(page, rows);
  await expect(
    page.getByText(
      'Duplicate timestamps detected if this column is used as time.',
    ),
  ).toBeVisible();
  await choice(page, 'Time column', 'timestamp');
  await choice(page, 'Time units', 'Seconds');
  await page.getByRole('button', { name: 'Select ECG', exact: true }).click();
  await expect(
    page.getByRole('button', { name: 'Analyze ECG', exact: true }),
  ).toBeDisabled();
  await expect(page.getByLabel('Import validation')).toContainText(
    'strictly increasing',
  );
});

test('new uploads reset units, channel and rate; excessive missing samples and short files cannot analyze', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const rows = ['signal'];
  for (let i = 0; i < 1000; i++) rows.push(`${Math.sin(i / 30)}`);
  await upload(page, rows);
  await page
    .getByRole('button', { name: 'Select signal', exact: true })
    .click();
  await page
    .getByRole('spinbutton', { name: 'Sampling frequency' })
    .fill('500');
  await choice(page, 'Amplitude units', 'mV');
  await expect(page.getByLabel('Import validation')).toContainText(
    'Extremely short',
  );
  await expect(
    page.getByRole('button', { name: 'Analyze ECG', exact: true }),
  ).toBeDisabled();
  await page.getByRole('button', { name: 'Change', exact: true }).click();
  const replacement = ['label,signal'];
  for (let i = 0; i < 2000; i++)
    replacement.push(`row,${i % 25 === 0 ? '' : Math.sin(i / 30)}`);
  await page.getByLabel('ECG file', { exact: true }).setInputFiles({
    name: 'missing.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(replacement.join('\n')),
  });
  await expect(
    page.getByRole('combobox', { name: 'Amplitude units' }),
  ).toContainText('Unknown');
  await expect(
    page.getByRole('combobox', { name: 'ECG channel', exact: true }),
  ).toContainText('Select ECG channel');
  await expect(
    page.getByRole('spinbutton', { name: 'Sampling frequency' }),
  ).toHaveValue('');
  await page
    .getByRole('button', { name: 'Select signal', exact: true })
    .click();
  await page
    .getByRole('spinbutton', { name: 'Sampling frequency' })
    .fill('500');
  await expect(page.getByLabel('Import validation')).toContainText(
    'More than 2%',
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
