// Offline artifact verification. Exported blank responses are test output, never annotations.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const require = createRequire(path.join(root, 'frontend/package.json'));
const { chromium } = require('@playwright/test');
const packet = path.resolve(process.argv[2]);
const output = path.resolve(process.argv[3]);
const manifest = JSON.parse(await fs.readFile(path.join(packet, 'custodian/manifest.json'), 'utf8'));
assert.equal(manifest.cases.length, 400);
const browser = await chromium.launch({ headless: true });
const results = [];
try {
  for (const slot of ['R1', 'R2']) {
    const context = await browser.newContext({ acceptDownloads: true });
    const page = await context.newPage();
    const errors = [];
    const network = [];
    page.on('pageerror', error => errors.push(String(error)));
    page.on('request', request => { if (/^https?:/.test(request.url())) network.push(request.url()); });
    await page.goto(pathToFileURL(path.join(packet, slot, 'index.html')).href);
    assert.equal(await page.locator('#case option').count(), 400);
    assert.equal(await page.locator('#label').inputValue(), '');
    assert.equal(await page.locator('#person').inputValue(), '');
    assert.equal(await page.locator('#independent').isChecked(), false);
    await page.locator('#start').fill('1');
    await page.locator('#end').fill('3');
    await page.locator('#zoom').click();
    assert.match(await page.locator('#scale').textContent(), /1.00–3.00 seconds/);
    await page.locator('#case').selectOption('399');
    assert.match(await page.locator('#heading').textContent(), /Case 400/);
    assert.equal(await page.locator('#label').inputValue(), '');
    const pending = page.waitForEvent('download');
    await page.locator('#export').click();
    const download = await pending;
    const response = JSON.parse(await fs.readFile(await download.path(), 'utf8'));
    assert.equal(response.reviewer_slot, slot);
    assert.equal(response.packet_hash, manifest.packet_hash);
    assert.equal(response.responses.length, 400);
    assert.ok(response.responses.every(row => row.label === ''));
    assert.equal(response.independent_review, false);
    assert.equal(response.person_id, '');
    assert.deepEqual(errors, []);
    assert.deepEqual(network, []);
    results.push({ slot, cases: 400, zoom: 'passed', last_case_navigation: 'passed', blank_export: 'passed', network_requests: 0, javascript_errors: 0 });
    await context.close();
  }
} finally {
  await browser.close();
}
await fs.writeFile(output, JSON.stringify({ status: 'passed', packet_hash: manifest.packet_hash, results }, null, 2) + '\n', { flag: 'wx' });
console.log(JSON.stringify({ status: 'passed', reviewer_bundles: results.length, cases_each: 400 }));
