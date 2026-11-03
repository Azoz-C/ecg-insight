# Priority 5R verification report

## Backend and source integrity

- Focused Priority 1–4 regression: `pytest -q tests/test_measurement_validity.py tests/test_priority2r_phase3.py tests/test_delineation.py tests/test_delineation_api.py tests/test_provider.py tests/test_api.py tests/test_processing.py`: **138 passed**, four warnings (two existing dependency deprecations and two NumPy warnings from the nonfinite-input test).
- Final new and existing quality engine tests: `pytest -q tests/test_priority5_evidence.py tests/test_priority5r_artifacts.py tests/test_priority5_raw_view.py`: **33 passed**, two dependency deprecations. Controlled examples include baseline, 50/60 Hz, Nyquist and insufficient duration, scale, sparse QRS-like pulse, synthetic transient, gap/interpolation, plateau crossing, candidate rails, numeric extremes, exclusive boundaries, legacy NPZ and bounded raw access. An actual 1,005,000-sample archive exceeds the 1,000-window whole-request limit but returns a correct late bounded region.
- Existing quality and staged-quality suites plus an earlier run of the new tests: **75 passed**, two dependency deprecations. These tests establish deterministic engineering behavior, not artifact sensitivity, specificity or clinical validity.
- Ruff for changed backend code and tests: **passed**. Final frontend `npm run typecheck` and `npm run lint`: **passed**. `git diff --check` passed; line-ending conversion notices were emitted.
- All seven protected source hashes listed in [remediation audit](remediation-audit.md) match the starting freeze. The first broad run found a source-guard failure because the historic P4R viewer pin did not account for committed Priority 5 quality integration and the pre-existing uncommitted viewer edit. The guard was reconciled using exact, narrowly allowed documented hashes; other hashes and frozen research evidence remain unchanged. The full rerun passed. See [source-guard audit](source-guard-audit.md).

## Browser and system

The combined Playwright run of `quality-evidence.spec.ts`, `importing.spec.ts`, `workspace.spec.ts` and `delineation.spec.ts` produced **17 passed and one timeout**. The timeout occurred at the final reload of the 105,000-sample import test, after its three analyses and actual evidence refreshes. Trace timings showed accumulated analysis/inspection and rendering time, rather than a stuck assertion. The single large-input test received a scoped 180-second timeout; no assertion was removed. The final rerun of `quality-evidence.spec.ts` and `importing.spec.ts` produced **7 passed**, including that test and the newly added 10 kHz request-cap case.

The combined run covered the existing workspace, report, PQRST overlay, import and history. The long-recording fixture checks initial viewport request, partial visible range, later pan/zoom, cache return, out-of-order/aborted response handling, and actual report scope. Live configuration and channel reconfiguration verify revision-aware refresh. This fixture simulates long-recording browser responses and does not establish physiological performance; the backend long-archive test independently exercises actual storage and signal evidence.

All browser services used isolated local demo/synthetic data and `AI_PROVIDER=none`. No paid external API call or scientific retraining occurred. The pre-existing user viewer legend modification was preserved separately and was not staged as part of the feature commit. Local ignored test databases/logs remain local; local test services were stopped.

## Limits

A 16 MiB quality-context cap and per-request interval limits remain. ZIP seeks can take time linear in the preceding compressed data, and partial reads do not verify the member's full CRC unless the end is read. The waveform signal endpoint retains its pre-existing array-loading behavior. A very wide view or report selection automatically loads its first bounded portion and identifies the rest as unloaded; navigation loads the next requested region. There is no production quality classifier, clinical interpretation, artifact-absence guarantee, calibrated baseline/mains detection threshold, or motion-cause inference.
