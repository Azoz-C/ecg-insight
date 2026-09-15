# Step 1: staged research quality integration

Implemented locally as **Research / Experimental**. No model retraining, threshold optimization, dataset extraction, new experiment, or deployment occurred. Training scripts and completed research results remain unchanged.

The frozen BUT QDB model reports its native class and three probabilities for 10-second windows, using the saved configuration, feature order, missing-value indicators, imputation, scaling, coefficients, temperature calibration and argmax decision. The Challenge 2017 model preserves its own feature order, preprocessing and Platt calibration, with exact threshold **0.09927344557931661**.

| Native QDB result | Challenge flag | Combined review status |
|---|---|---|
| Class 3 | Either | `poor_quality` |
| Class 1 or 2 | True | `requires_review` |
| Class 1 or 2 | False | `no_additional_warning` |

Missing outputs remain unavailable. A missing/corrupt secondary model or failed secondary inference logs a warning and preserves the primary result. A secondary warning never changes the native class.

Challenge regions cover sequential approximately 30-second blocks, aligned to three native windows, including a remaining tail. Each uses the unchanged original 5–10-second partition and median/mean/min/max/p10/p90/fraction-unavailable aggregation. Regions shorter than 30 seconds carry the explicit short/out-of-domain limitation; below 5 seconds no severe-noise probability is emitted. QDB runs independently, with 5–10-second tails labeled limited and shorter windows unavailable. Long recordings expose per-region probabilities/flags and flagged counts/fractions, without an averaged probability or invented overall native class.

The existing Quality panel shows native classes/probabilities, separate severe-noise regions, frozen threshold, SQIs, research information and clickable region selection. The graph adds a separate warning strip. Legacy score displays were removed from supporting views. The assistant receives separate outputs, SQIs, absolute window/region times and model limitations; its prompt and demo explanation preserve the distinction. Methods and public metadata describe the staged rule without exposing internal artifact paths.

Validation:

- **21 new targeted integration tests passed**, including frozen inference parity (absolute tolerance 1e-14), exact threshold boundary, all staged class combinations, unavailable/corrupt artifacts, failed secondary inference, short/long inputs, aggregation and fixed settings, fractional sampling rates, metadata and assistant separation.
- Two existing quality/localization and API migration tests passed during development.
- The full backend suite ran **once**: 141 passed and one obsolete no-model assertion failed. That assertion was updated to check the new region selection and passed on a targeted rerun. No full-suite repeat was performed.
- Frontend TypeScript check, production build and lint of changed frontend files passed; changed backend implementation and new tests passed Ruff. Browser interaction tests were updated but not executed. No browser visual QA or Docker image build was performed.
- Two existing dependency deprecation warnings remain (Starlette/httpx and AnyIO).

Scientific limits remain: Challenge `~` differs from QDB Class 3; external severe-class evidence was concentrated in one QDB subject and had a substantial false-warning burden. Short-region estimates have a duration-domain limitation. Calibration on the source datasets does not establish calibration or clinical validity on uploaded ECGs. Absence of a warning does not establish clean signal.

## Files changed or added

**Backend runtime, API and assistant:**

- [backend/app/models.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/models.py>)
- [backend/app/quality/inference.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/quality/inference.py>)
- [backend/app/quality/research_runtime.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/quality/research_runtime.py>)
- [backend/app/quality/features.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/quality/features.py>)
- [backend/app/ai/context.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/ai/context.py>)
- [backend/app/ai/providers.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/ai/providers.py>)
- [backend/app/storage.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/storage.py>)
- [backend/app/main.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/app/main.py>)
- [backend/Dockerfile](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/Dockerfile>)

**Existing UI and Methods:**

- [frontend/types/ecg.ts](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/types/ecg.ts>)
- [frontend/components/ecg/quality-panel.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/ecg/quality-panel.tsx>)
- [frontend/components/ecg/quality-methods.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/ecg/quality-methods.tsx>)
- [frontend/components/ecg/ecg-viewer.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/ecg/ecg-viewer.tsx>)
- [frontend/components/ecg/segment-panel.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/ecg/segment-panel.tsx>)
- [frontend/components/ecg/compare-panel.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/ecg/compare-panel.tsx>)
- [frontend/components/ecg/workspace.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/ecg/workspace.tsx>)
- [frontend/components/report.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/components/report.tsx>)
- [frontend/app/recordings/page.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/app/recordings/page.tsx>)
- [frontend/app/methods/page.tsx](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/app/methods/page.tsx>)

**Targeted tests and updated existing expectations:**

- [backend/tests/test_staged_quality.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/tests/test_staged_quality.py>)
- [backend/tests/test_api.py](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/backend/tests/test_api.py>)
- [frontend/tests/workspace.spec.ts](<C:/Users/ASUS/Documents/ChatGPT/AI-integrated ECG filtration/frontend/tests/workspace.spec.ts>)

**Integration records:** this note, `docs/step1-integrity-before.json`, and `docs/step1-integrity-after.json`.

## Frozen artifact integrity

All three models are byte-for-byte unchanged. All 70 snapshotted model/metadata, report and research-code files matched their before hashes.

- butqdb-sqi-v2-research.json: `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794`
- challenge2011-sqi-v2-research.json: `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031`
- challenge2017-noise-sqi-v1.json: `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a`
