# Verification record — 9 September 2026

Verified locally on Windows with Python 3.13, Node.js, Next.js 16.3.4, and Chromium through Playwright. This records software behavior, not clinical validation.

| Check | Result |
| --- | --- |
| Backend tests, `uv run pytest -q` | 67 passed |
| Python lint, `uv run ruff check app tests` | Passed |
| Frontend lint, `npm run lint` | Passed |
| Production build and TypeScript validation, `npm run build` | Passed; all eight application route patterns generated |
| Browser tests against the production build, `npm run test:e2e` | All 12 scenarios passed; one initial connection refusal during server startup passed on a health-checked `playwright test --last-failed` rerun |
| Dependency audit, `npm audit --audit-level=low` | No known vulnerabilities reported at verification time |

## Behavioral evidence

- Importer correction adds 21 backend tests and four browser scenarios. The 104,999-sample RRest-like fixture requires explicit channel/rate selection, passes exactly Column 2 at 500 Hz to analysis, reports 209.998 seconds, and retains Unknown numeric amplitude values. Browser checks verify channel previews, actual processed-channel changes, rate-dependent duration/filter changes, persisted settings, and no page or console errors in the complete import/reconfigure flow.
- Seconds/milliseconds/microseconds, selected-time-column changes, duplicate/irregular timestamps, missing samples, short files, and metadata resets are covered. Reconfiguration clears stale regions/chat and rejects late assistant responses. See [importer correction](importer-fix.md) for the complete changed-file list and remaining assumptions.
- Explicit `npm run typecheck`, frontend lint, Python lint, and the final production build passed after the importer changes.

- Known-rate synthetic ECGs at 45, 60, 72, 120 and 180 BPM, in positive and negative polarity, recover the expected rate within 1 BPM and locate the scheduled R peaks within 30 ms in the tested cases.
- Measured sinusoidal test signals verify Butterworth pass-band preservation, out-of-band attenuation, phase preservation, and 50/60 Hz notch attenuation.
- Import tests cover CSV/TXT delimiters, sampling frequency, duplicate and irregular timestamps, malformed input, missing gaps, upload limits, and unchanged original samples across filtering.
- RR tests verify exclusion counts, HR arithmetic, and avoiding false successive pairs across rejected intervals. Segment tests require both R timestamps to lie inside the selected region.
- Quality tests verify flat, noisy, clipped, and uncalibrated input behavior. A zero signal yields no detected peaks, sustained-flat metrics, and unavailable acceptability probability.
- API tests cover browser-owner isolation, annotations, persistent A/B regions, comparison, renaming/deletion, viewport point budgets, no-key assistant behavior, urgent-symptom fallback, and stale-revision context protection.
- Provider tests use a mocked HTTP transport to verify bounded context and rejection of fabricated clickable references. External provider failures become explicit recoverable messages.
- Browser tests exercise a real mouse drag over Plotly, CSV mapping/import, filters, RR and frequency panels, beat navigation, assistant unavailable/demo modes, annotations, event jumps, side-by-side comparison, history persistence, and the printable report.
- Responsive screenshots were checked at 1920×1080, 1440×900, 1366×768, 768×1024, and 390×844. The waveform remains usable; controls and assistant adapt on smaller screens. The full workflow test records no uncaught browser page errors.
- The report's print-media screenshot was visually inspected; the filtered ECG, metadata, metrics, events, annotations, assistant revision labels, and limitations are present.

Screenshots and Playwright traces are generated under `frontend/test-results/` and intentionally excluded from source control. Test recordings are synthetic and private to their own browser-session cookies.

## Remaining validation boundaries

- No real patient recording or annotated clinical dataset was used. Sensitivity, positive predictive value, lead/device generalization, and diagnostic performance have not been established.
- No paid/external AI request was sent and no API credential was configured. Provider-specific compatibility and model behavior require validation by the deploying operator.
- No trained classification model or live Bluetooth acquisition is implemented. The application labels those capabilities unavailable or future work.
- Docker Compose files are supplied but were not run because Docker Engine was unavailable in this environment.
- Production-scale concurrency, long-recording load tests, formal accessibility certification, account authentication/recovery, encrypted storage, and organizational compliance require separate deployment work.
- The backend test dependencies emit two upstream deprecation warnings; tests pass. These warnings do not occur in the application UI.


## SQI v2 verification — 2026-09-10

81 backend tests and 13 browser tests passed. Ruff, frontend lint, TypeScript and production build passed. The actual local RRest original retains 500 Hz, 104,999 samples, 105 beats and 30.03796 BPM. No trained model, probability calibration or independent noise-dataset validation is claimed. See [full quality report](quality-report.md).
