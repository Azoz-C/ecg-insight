import { test, expect, type Page } from '@playwright/test';
import type { Recording } from '../types/ecg';

async function loadDemo(page: Page) {
  await page.goto('/');
  const created = page.waitForResponse(
    (r) => r.url().endsWith('/api/ecg/demo') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Try Sample Recording' }).click();
  await expect(page).toHaveURL(/workspace\/[a-f0-9-]+/);
  await expect(
    page.getByRole('heading', { name: 'ECG signal explorer' }),
  ).toBeVisible();
  await expect(
    page.locator('.ecg-plot .scatterlayer .trace').first(),
  ).toBeVisible();
  return (await (await created).json()) as Recording;
}

test('research quality, input SQIs, configuration and timeline selection', async ({
  page,
}) => {
  const record = await loadDemo(page);
  await page.getByRole('button', { name: 'Dismiss guide' }).click();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Signal Quality', exact: true }),
  ).toBeVisible();
  await expect(page.locator('.quality-score')).toContainText(
    'Research / Experimental',
  );
  await expect(page.locator('.quality-score')).not.toContainText('/ 100');
  const native = record.analysis.quality.qdb_windows[0].qdb_quality_class;
  await expect(
    page.getByText(`Signal quality: Class ${native}`, { exact: true }).first(),
  ).toBeVisible();
  await expect(
    page
      .getByText('No automatic warning. This does not establish readability.', {
        exact: true,
      })
      .first(),
  ).toBeVisible();
  await page.getByRole('combobox', { name: 'Quality mains frequency' }).click();
  await page.getByRole('option', { name: '50 Hz', exact: true }).click();
  const updated = page.waitForResponse(
    (r) => r.url().endsWith('/quality') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Update quality indicators' }).click();
  expect((await updated).status()).toBe(200);
  await expect(
    page.getByRole('combobox', { name: 'Quality mains frequency' }),
  ).toContainText('50 Hz');
  await page
    .getByRole('button', {
      name: 'Inspect quality window 10 to 20 seconds',
      exact: true,
    })
    .click();
  await expect(
    page.getByRole('heading', { name: /Selected segment/ }),
  ).toBeVisible();
  await expect(
    page.getByText(
      '00:10.00–00:20.00 · local input measurements (frozen QDB configuration)',
      { exact: true },
    ),
  ).toBeVisible();
  // Exercise the warning UI with a response fixture; frozen runtime behavior is
  // verified in backend tests. The native class and probabilities stay intact.
  const q = record.analysis.quality;
  Object.assign(q.severe_noise_regions[0], { probability: 0.7, flagged: true });
  Object.assign(q, {
    challenge2017_noise_flag: true,
    severe_noise_flagged_regions: 1,
    severe_noise_flagged_fraction: 0.5,
    combined_review_status: 'requires_review',
  });
  for (const w of q.qdb_windows.filter((w) => w.end <= 30))
    Object.assign(w, {
      challenge2017_noise_probability: 0.7,
      challenge2017_noise_flag: true,
      combined_review_status:
        w.qdb_quality_class === 3 ? 'poor_quality' : 'requires_review',
    });
  await page.route(`**/api/ecg/${record.id}`, (route) =>
    route.fulfill({ json: record }),
  );
  await page.reload();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByText('Severe-noise warning detected — review recommended.', { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText(`Signal quality: Class ${native}`, { exact: true }).first(),
  ).toBeVisible();
  const warningRegion = page.getByRole('button', {
    name: 'Inspect severe-noise region 0 to 30 seconds',
    exact: true,
  });
  await expect(warningRegion).toContainText('70.0% noisy probability');
  await warningRegion.click();
  await expect(
    page.getByRole('heading', {
      name: 'Selected segment · 0.00–30.00 s',
      exact: true,
    }),
  ).toBeVisible();
  await page.goto('/methods');
  await expect(
    page.getByRole('heading', { name: 'Current model metadata' }),
  ).toBeVisible();
  await expect(
    page.getByText(/"model_status": "research_experimental"/),
  ).toBeVisible();
});

test('complete demo, plot selection, filtering, beat explorer, assistant fallback, annotations and report', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await loadDemo(page);
  await page.getByRole('button', { name: 'Dismiss guide' }).click();
  // Actual pointer drag on Plotly's plot surface, not a mocked selection event.
  const drag = page.locator('.ecg-plot .nsewdrag');
  const box = await drag.boundingBox();
  expect(box).toBeTruthy();
  await page.mouse.move(box!.x + box!.width * 0.2, box!.y + box!.height * 0.4);
  await page.mouse.down();
  await page.mouse.move(
    box!.x + box!.width * 0.65,
    box!.y + box!.height * 0.7,
    { steps: 12 },
  );
  await page.mouse.up();
  await expect(
    page.getByRole('heading', { name: /Selected segment/ }),
  ).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Ask AI About This Segment' }),
  ).toBeEnabled();
  await page.getByRole('button', { name: 'Ask AI About This Segment' }).click();
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(page.locator('.chat-answer').last()).toContainText(
    'AI Assistant is not configured',
  );
  await page.getByRole('combobox', { name: 'Assistant mode' }).click();
  await page.getByRole('option', { name: 'Demo explainer' }).click();
  await page
    .getByRole('textbox', { name: 'Ask the ECG Assistant' })
    .fill('Compare this selected section with the rest of the recording.');
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(page.locator('.chat-answer').last()).toContainText(
    'Measured facts',
  );
  await expect(
    page.getByText('Evidence provenance', { exact: true }).last(),
  ).toBeVisible();
  await expect(
    page
      .locator('.chat-links')
      .last()
      .getByRole('button', { name: /Selected segment/ }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Annotate', exact: true }).click();
  await page
    .getByRole('textbox', { name: 'Annotation title' })
    .fill('Review selected timing');
  await page
    .getByRole('textbox', { name: 'Annotation notes' })
    .fill('Educational review note');
  await page.getByRole('button', { name: 'Save annotation' }).click();
  await expect(
    page.getByText('Review selected timing', { exact: true }).last(),
  ).toBeVisible();
  await page.getByRole('spinbutton', { name: 'Low-pass cutoff' }).fill('35');
  await page.getByRole('button', { name: 'Apply filters' }).click();
  await expect(
    page.getByText('Analysis updated', { exact: true }),
  ).toBeVisible();
  await page.getByRole('tab', { name: 'Rhythm', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'RR intervals & heart rate' }),
  ).toBeVisible();
  await page.getByRole('tab', { name: 'Beats', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Beat Explorer' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Next beat', exact: true }).click();
  await expect(page.getByRole('heading', { name: /Beat 2 at/ })).toBeVisible();
  await page.getByRole('tab', { name: 'Signal Quality', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Quality Timeline' }),
  ).toBeVisible();
  await page.getByRole('tab', { name: 'Frequency', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Power spectral density' }),
  ).toBeVisible();
  await page.getByRole('link', { name: 'Export report', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'ECG analysis report' }),
  ).toBeVisible();
  await expect(
    page.getByRole('heading', { name: 'Limitations & provenance' }),
  ).toBeVisible();
  await page.emulateMedia({ media: 'print' });
  await page.screenshot({
    path: 'test-results/report-print.png',
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test('legacy assistant history without provenance remains readable', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const record = await loadDemo(page);
  await page.route(`**/api/ecg/${record.id}/conversation`, (route) =>
    route.fulfill({
      json: [
        {
          role: 'assistant',
          content: 'Historical response with no retained evidence provenance.',
        },
      ],
    }),
  );
  await page.reload();
  await expect(page.locator('.chat-meta')).toContainText(
    'LEGACY HISTORY · EVIDENCE PROVENANCE UNKNOWN',
  );
  await expect(page.locator('.chat-answer')).toContainText(
    'Historical response with no retained evidence provenance.',
  );
  expect(errors).toEqual([]);
});

test('CSV upload detects columns, imports a known signal and persists history', async ({
  page,
}) => {
  await page.goto('/workspace');
  const rows = ['time,ecg'];
  for (let i = 0; i < 2500; i++) {
    const t = i / 250;
    let value = 0.02 * Math.sin(t);
    for (let beat = 0.7; beat < 9.5; beat += 1)
      value +=
        Math.exp(-0.5 * ((t - beat) / 0.012) ** 2) -
        0.2 * Math.exp(-0.5 * ((t - beat - 0.035) / 0.014) ** 2) +
        0.25 * Math.exp(-0.5 * ((t - beat - 0.24) / 0.06) ** 2);
    rows.push(`${t},${value}`);
  }
  await page.getByLabel('ECG file', { exact: true }).setInputFiles({
    name: 'known-60bpm.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(rows.join('\n')),
  });
  await expect(
    page.getByRole('heading', { name: 'Configure Recording' }),
  ).toBeVisible();
  await expect(
    page.getByRole('combobox', { name: 'ECG channel', exact: true }),
  ).toContainText('Select ECG channel');
  await page.getByRole('button', { name: 'Select ecg', exact: true }).click();
  await page.getByRole('combobox', { name: 'Time units', exact: true }).click();
  await page.getByRole('option', { name: 'Seconds', exact: true }).click();
  await page.getByRole('button', { name: 'Analyze ECG', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: /known-60bpm/ }),
  ).toBeVisible();
  await expect(
    page.locator('.stat').filter({ hasText: 'Average HR' }),
  ).toContainText('60.0');
  await page.getByRole('link', { name: 'Recordings', exact: true }).click();
  await expect(
    page.getByRole('link', { name: /known-60bpm.csv Uploaded/ }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Rename known-60bpm.csv' }).click();
  await page
    .getByRole('textbox', { name: 'Recording name' })
    .fill('Known-rate validation');
  await page.getByRole('button', { name: 'Save name', exact: true }).click();
  await expect(
    page.getByRole('link', { name: /Known-rate validation Uploaded/ }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole('link', { name: /Known-rate validation Uploaded/ }),
  ).toBeVisible();
});

test('event navigation and side-by-side comparison use real segment statistics', async ({
  page,
}) => {
  await loadDemo(page);
  await page.getByRole('button', { name: 'Dismiss guide' }).click();
  await page
    .getByRole('button', { name: /Long RR interval.*requires review/ })
    .first()
    .click();
  await expect(
    page.getByRole('heading', { name: /Selected segment/ }),
  ).toContainText('23.');
  await page.getByRole('button', { name: 'Save as A', exact: true }).click();
  await page
    .getByRole('button', { name: 'Clear selection', exact: true })
    .click();
  await page
    .getByRole('spinbutton', { name: 'Segment start', exact: true })
    .fill('3');
  await page
    .getByRole('spinbutton', { name: 'Segment end', exact: true })
    .fill('8');
  await page.getByRole('button', { name: 'Select', exact: true }).click();
  await page.getByRole('button', { name: 'Save as B', exact: true }).click();
  await page
    .getByRole('button', { name: 'Compare A / B', exact: true })
    .click();
  await expect(page.getByRole('heading', { name: /Segment A/ })).toBeVisible();
  await expect(page.getByRole('heading', { name: /Segment B/ })).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Ask AI to Compare' }),
  ).toBeEnabled();
});

for (const size of [
  { width: 1920, height: 1080 },
  { width: 1440, height: 900 },
  { width: 1366, height: 768 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
]) {
  test(`responsive workspace at ${size.width}x${size.height}`, async ({
    page,
  }) => {
    await page.setViewportSize(size);
    await loadDemo(page);
    await page.getByRole('button', { name: 'Dismiss guide' }).click();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
    ).toBeTruthy();
    const box = await page.locator('.ecg-plot').boundingBox();
    expect(box!.width).toBeGreaterThan(
      size.width < 800 ? size.width * 0.7 : 450,
    );
    expect(box!.height).toBeGreaterThan(280);
    if (size.width < 1250) {
      await page
        .getByRole('button', { name: 'Assistant', exact: true })
        .click();
      await expect(
        page.getByRole('textbox', { name: 'Ask the ECG Assistant' }),
      ).toBeVisible();
      await page
        .getByRole('button', { name: 'Close assistant', exact: true })
        .click();
    }
    await page.screenshot({
      path: `test-results/workspace-${size.width}.png`,
      fullPage: true,
    });
  });
}
