# ECG Insight

A working ECG analysis application for biomedical engineering research and education. Import a CSV/TXT recording, inspect raw and filtered waveforms, select a time region, explore detected beats, compare segments, and chat with the assistant about ECG measurements, concepts, or everyday topics.

[See automatic filtering on a noisy ECG](artifacts/ecg-filter-comparison/raw-vs-filtered.png) · [PDF](artifacts/ecg-filter-comparison/raw-vs-filtered.pdf) · [Paired samples](artifacts/ecg-filter-comparison/comparison.csv)

The comparison shows seconds 310–320 of the MLII channel from record 118e06 at 360 Hz. ECG Insight processed a 30-second excerpt through its upload and analysis API using the default 0.5–40 Hz bandpass and baseline removal. The CSV contains the original and filtered values in mV. Source: George Moody and Roger Mark, [MIT-BIH Noise Stress Test Database v1.0.0](https://physionet.org/content/nstdb/1.0.0/), PhysioNet, [ODC Attribution 1.0](https://opendatacommons.org/licenses/by/1-0/). Original study: Moody GB, Muldrow WE, Mark RG. *A noise stress test for arrhythmia detectors*. Computers in Cardiology 1984, 11:381–384.

**Research / Educational Use. ECG Insight is not a certified diagnostic medical device and does not provide medical diagnoses.** The peak detector and rhythm flags are experimental. Quality exposes descriptive SQIs; the probability meter is disabled pending application calibration. Software verification on synthetic signals is not clinical validation.

## Run locally

Step 8 engineering corrections and research preparation are documented in [Step 8 status and operating guide](docs/step8/README.md). Quality schema 4 exposes original-sample validity, preserves historical revisions on reads, and bounds assistant context. Blinded reviewer packets and gated experiment tools are ready; independent labels and scientific promotion remain pending. See the [obstacle-closure matrix](docs/step8/closure-matrix.md).

Uploads require explicit ECG channel selection, a valid sampling rate, and confirmation of units (default Unknown). Use **Recording Settings** to correct an existing uploaded recording. See [importer correction and remaining limits](docs/importer-fix.md).

Requirements: **Node.js 22.13+**, **Python 3.11–3.14** (tested with 3.13), and [uv](https://docs.astral.sh/uv/). No AI key, model file, or external dataset is needed.

From the repository root, optionally copy `.env.example` to `.env`. The defaults work without this step.

Terminal 1 — backend:

```sh
cd backend
uv sync --frozen
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Terminal 2 — frontend:

```sh
cd frontend
npm ci
npm run dev
```

Open **http://127.0.0.1:3000** and choose **Try Sample Recording**. On Windows PowerShell, `npm.cmd` can replace `npm` if execution policy blocks `npm.ps1`.

API health: `http://127.0.0.1:8000/api/health`. Interactive OpenAPI documentation: `http://127.0.0.1:8000/docs`.

### Production build on your server

```sh
cd frontend
npm run build
npm run start
```

Run the backend without `--reload`. Start it from `backend/` so relative SQLite and data paths resolve consistently. The frontend proxies `/api/*` to FastAPI. Set `API_INTERNAL_URL` in `frontend/.env.local` before building if FastAPI is elsewhere. The destination is part of Next.js's generated rewrite configuration, so rebuild after changing it.

`docker compose up --build` is also provided for a self-hosted installation: only the frontend binds to loopback, and SQLite plus recordings persist in the `ecg-data` volume. Docker requires a local Docker Engine; it is not required for development. The compose files must be tested in the destination Docker environment.

## Architecture

```mermaid
flowchart LR
    Upload[CSV / TXT] --> Ingest[Validated ingestion]
    Demo[Labeled synthetic source] --> Pipeline
    Ingest --> Pipeline[FastAPI · NumPy · SciPy]
    Pipeline --> Data[Immutable analysis revisions / compressed arrays]
    Pipeline --> Metrics[Typed measurements · beats · quality · events]
    Metrics --> UI[Next.js · React · TypeScript · Plotly]
    UI --> Region[Region / beat selection]
    Region --> Context[Bounded ECG context engine]
    Metrics --> Context
    Context --> Provider[None / deterministic demo / OpenAI-compatible / local]
    Provider --> UI
    DB[(SQLite via SQLAlchemy)] --- Data
    DB --- Region
```

- `frontend/app`: landing, workspace, recordings, methods, future live page, printable report.
- `frontend/components/ecg`: Plotly rendering, controls, selection, comparison, beat and metric panels.
- `frontend/components/assistant`: persistent conversation and clickable references.
- `frontend/lib/workspace-state.ts`: typed reducer for recording, viewport, selection, beat, and view state.
- `backend/app/processing`: separate preprocessing, filters, peaks, beats, features, quality, rhythm, and pipeline modules.
- `backend/app/ai`: typed context construction, provider interface, system prompt, bounded provider transport, deterministic demo.
- `backend/app/ml`: classifier contract, model resampling helper, labels, and unconfigured registry.
- `backend/app/sources.py`: uploaded-file and synthetic sources; explicit future Bluetooth interface.
- `backend/app/storage.py`: SQLAlchemy repository, owner-scoped sessions, immutable analysis revisions, and compressed array storage.

The working application uses **Next.js App Router**, not the generated Sites/Vinext runtime. The Sites scaffold supplied accessible UI primitives. Its optional Vite configuration is retained for provenance, but is not used by the run/build scripts. This full application needs a Python service and a writable persistent volume; a standalone Cloudflare Worker deployment cannot run the NumPy/SciPy backend. No partial frontend is presented as a hosted analysis service.

## What works

- CSV/TXT drag-and-drop and browsing, delimiter/header detection, column mapping, seconds/ms/µs time units, estimated or overridden sample rate, mV/µV/V/ADC/unknown amplitudes, optional ADC calibration.
- Malformed-table, duplicate-timestamp, irregular-sampling, missing-data, numeric-range, minimum-duration, sample-count and upload-size validation.
- Immutable raw signal, separately inspectable baseline/band-pass/final outputs, configurable zero-phase filters, and re-analysis with versioned results.
- ECG-oriented energy-based R detection, beat windows, RR/HR statistics, Pearson morphology comparisons, measured quality indicators, and traceable heuristic events.
- Zoom, pan, hover measurements, R markers, raw/filtered overlays, region drag-selection, annotations, fullscreen, timeline mini-map, viewport decimation, and higher detail on zoom.
- Region statistics with complete-boundary RR handling; segment A/B side-by-side waveform and measurement comparison.
- Beat explorer with previous/next navigation, individual vs average waveform, flags, and assistant questions.
- RR series/distribution, HR over time, average-beat overlays, quality windows, and raw/filtered Welch PSD.
- Assistant unavailable state, optional deterministic demo, external/local provider adapter, selected context, conversation persistence, and validated clickable references.
- Browser-session history, rename/delete, persisted annotations/regions, printable report with ECG plot, methods page, advanced numerical panel, responsive controls/assistant drawers.
- Keyboard shortcuts: **R** reset, **F** raw/filtered, **A** annotate selection, **Esc** clear, **←/→** beat navigation in Beat Explorer.

## Signal processing and scientific limits

See the application's **Methods** page and [docs/methods.md](docs/methods.md).

1. Validate time and signal. Normalize calibrated amplitude to mV; retain the original uploaded file. Missing internal samples (≤2% total, gaps ≤100 ms) can be linearly interpolated into a new representation. Reject larger or edge gaps.
2. Optional independent 0.5 Hz/order-2 baseline high-pass, configurable Butterworth band-pass (default 0.5–40 Hz/prototype order 4), and optional 50/60 Hz Q=30 notch. Forward/backward application gives zero phase and squares the one-pass magnitude response. A band-pass has 2N poles before forward/backward application.
3. Pan–Tompkins-inspired QRS energy detection: 5–18 Hz detector filter, squared derivative, 120 ms integration, adaptive local threshold, 250 ms refractory period, absolute-amplitude R localization. This is **not** the original clinically evaluated Pan–Tompkins implementation.
4. `RR = diff(R timestamps)` and `HR = 60/RR_seconds`. Exclude intervals outside 250–2,500 ms from rate summaries but keep them visible and counted. Mean HR is mean instantaneous HR, not 60/mean RR.
5. SDRR uses sample standard deviation; RMSSD uses adjacent accepted RR intervals without bridging excluded intervals. **SDNN is deliberately unavailable** because normal-to-normal labels are not validated. No clinical HRV claim is made.
6. R-aligned −250/+450 ms beat windows are compared with the average using Pearson correlation. P/Q/S/T landmarks and QRS/full-beat duration are unavailable rather than invented.
7. Quality v2 computes independent input-window detector agreement, spectral ratios, sustained plateaus, median-template correlations, skewness and kurtosis. No manually weighted score, derivative-motion penalty, or unknown-unit amplitude penalty remains. See [quality report](docs/quality-report.md) for algorithms and offline research commands. Rhythm and morphology events are review prompts, not diagnoses.

The synthetic sample uses deterministic P/QRS/T-shaped Gaussian components with known beat scheduling, controlled noise, and unusual intervals. It is not a patient record. Its displayed measurements are computed, not preset example values.

## AI configuration

Default: `AI_PROVIDER=none`. The entire analysis pipeline works with no key. The UI shows **AI Assistant is not configured**. Select **Demo explainer** to get deterministic, measurement-based explanations; these are visibly labeled as not an LLM.

For OpenAI, set in root `.env` and restart FastAPI:

```dotenv
AI_PROVIDER=openai
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=your-provider-supported-model-id
OPENAI_API_KEY=your-key
```

For Gemini, set its key and the Gemini OpenAI-compatible endpoint in root `.env`, then restart FastAPI:

```dotenv
AI_PROVIDER=gemini
AI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
AI_MODEL=gemini-flash-lite-latest
GEMINI_API_KEY=your-gemini-key
```

Gemini uses a separate `GEMINI_API_KEY` setting so the key is not accidentally sent to the OpenAI endpoint. Use a model enabled for your Google AI project. The Gemini compatibility endpoint is beta; see [Google's OpenAI compatibility documentation](https://ai.google.dev/gemini-api/docs/openai).

For a local OpenAI-compatible server:

```dotenv
AI_PROVIDER=local
AI_BASE_URL=http://127.0.0.1:1234/v1
AI_MODEL=your-local-model-id
OPENAI_API_KEY=
```

`AI_PROVIDER=demo` sets the deterministic provider server-wide. Never commit real keys or put them in a `NEXT_PUBLIC_*` variable. Environment values are read only by FastAPI. Provider behavior, credentials, and external endpoint availability must be tested with your provider.

The strongly typed `AssistantContext` includes measured recording/segment/beat summaries, quality, filter configuration, limited relevant events, morphology, and classifier status. No raw ECG arrays or filenames are sent. Context is capped at 20 relevant events and 100 selected RR values/peaks. The provider receives the last six conversation turns and the current context. JSON responses are validated; text fallback is supported. References are checked against supplied context. Prompts prohibit diagnosis, invented measurements, visual-inspection claims, and treating the language model as the signal analyzer. Reported emergency symptoms receive an urgent-care message even without a provider.

## Persistence and privacy

- A random HttpOnly, SameSite=Strict browser cookie scopes recordings and pending uploads; the database stores only its hash. Every recording endpoint checks ownership. Random recording IDs alone do not grant access.
- Files are outside `public/`. SQLite stores metadata, references, annotations, regions, and conversation; array and result files live under `backend/data/<random-id>/`. Filter changes create immutable revisions and atomically switch the database reference. No large ECG arrays are placed in database rows.
- A new browser or cleared cookie cannot access prior recordings. This is a local research session model, **not** a multi-user account/login/recovery system. The session cookie has a 90-day lifetime; stored recordings do not auto-delete at cookie expiration.
- Delete a recording from history to remove all its revisions, original file, notes, and conversation. Abandoned import files older than 24 hours are cleaned on backend startup. Operators should configure retention, backups, disk limits, and secure access for their deployment.
- CORS and modifying-request Origin checks use `ALLOWED_ORIGINS`. Set `COOKIE_SECURE=true` behind HTTPS. Default processes/compose bind to loopback. Remote use requires TLS, explicit allowed origins, access control, upload/rate limits at the reverse proxy, and review of your data-handling obligations. SQLite and files are not encrypted at rest by this application.
- PostgreSQL can replace SQLite through SQLAlchemy's `DATABASE_URL` after installing its driver; schema migration/versioning and deployment testing are still required. Back up the database and data volume together.

## Tests

```sh
cd backend
uv run --group research pytest -q
  uv run --group research ruff check app research tests

  # Atomic local Challenge 2011 ZIP pipeline; no internet access is used.
  uv run --group research python -m research.run_quality_pipeline --zip "training/<challenge-2011.zip>" --labels training --workspace research/datasets --model research/models/quality-research.json --report research/reports/quality-test.json
```

```sh
cd frontend
npm run typecheck
npm run build
npx playwright install chromium
# With both local services running:
npm run test:e2e
```

Tests cover known-rate synthetic signals (including inverted polarity), filter attenuation and phase, notch behavior, RR/HR formulas, missing values, quality, selected boundaries, import failures, ownership, persistence, decimation, contextual demo explanations, and no-key behavior. Browser tests exercise actual pointer-drag selection, import, filters, reports, and 1920×1080, 1440×900, 1366×768, tablet, and mobile layouts.

## Add a trained classifier

Implement `ECGClassifier` from `backend/app/ml/model_interface.py` and use the three explicit methods for recording, segment, and beat inference. Document training datasets/licenses, expected lead, sample rate, normalization, label mapping, and model/version metadata. Use `resample_for_model` only when consistent with training. Register the adapter in `ml/inference.py`, add deterministic inference tests and held-out evaluation, and explicitly connect its outputs into `Analysis.classifier`. No predictions are emitted until that integration is implemented. The language-model assistant only explains resulting structured predictions; it is never the classifier.

## Screenshots

Browser-test screenshots are generated in `frontend/test-results/` (ignored). Add approved screenshots of the waveform workspace, beat explorer, and report here for publication. Do not include identifiable uploaded recordings in documentation.

## Future development

Annotated-dataset validation, trustworthy waveform delineation, trained classifiers, EDF/WFDB adapters, explicit irregular-time resampling, streaming hardware integration with causal filtering, multi-user authentication and retention controls, model-specific safety evaluations, database migrations, and deployment-scale load testing. The Live ECG page honestly describes the unimplemented Bluetooth path. Optional light mode, playback, and command palette are not included.
