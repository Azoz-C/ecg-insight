# Phase 6A — repository and delineation baseline

Audit date: 2026-11-04. This document describes the starting tree and source inspection, not a new accuracy experiment. A `complete` software status denotes availability under implemented rules, not clinical correctness. Phase 6A does not change the selected method or any signal-processing source.

## Starting identity and preservation boundary

The initial branch was `master`, HEAD `0d5c2a5a9c659b35ed8d567bde0ede5f0f56c3ef`; `origin` fetch and push both point to `https://github.com/Azoz-C/ecg-insight.git`. The six latest commits were `0d5c2a5`, `f8ea17b`, `0a81610`, `f65479a`, `66f0c57`, and `cb1e9fc`. The initial `git status --short --branch` showed one modified tracked file, `frontend/components/ecg/ecg-viewer.tsx`, and no untracked files. That user-owned edit reformats the conditional quality legend and was left intact. The working viewer hash below is therefore **not** the HEAD blob. The dedicated `codex/priority6-phase6a` branch was subsequently created at the same HEAD; no baseline file was reset.

Protected resources include the production detector and signal/validity pipeline, existing APIs and tests, the research-only C03 and other quality/model artifacts, frozen datasets and manifests, benchmark and evaluation outputs, acceptance criteria, and prior evidence in `docs/priority1*`, `docs/priority2*`, `docs/priority3/`, `docs/priority4/`, `docs/priority4r/`, `docs/priority5/` and `docs/priority5r/`. Do not overwrite the ignored QTDB local research copy; its previously verified acquisition identity is in `docs/priority4/priority4-qtdb-acquisition-2026-11-03.json` and its original partition and run freezes are in the adjacent protocol/freeze files. Priority 4R final-qualification manifests, method freezes, comparisons, gate results, diagnostics and benchmark outputs under `docs/priority4r/` are scientific evidence, not current development data. `backend/research/priority4/evaluate_qtdb.py`, `compare_independent.py`, and `benchmark_delineation.py` are existing evaluators and must be preserved with their inputs and reported scopes. The 77 previously evaluated QTDB records are exposed and must not be relabeled untouched.

The Priority 1 validity behavior is documented in `docs/priority1-signal-validity-aware-measurements.md`; Priority 2/2R detector work and source protection are in `docs/priority2/` and `docs/priority2r/`; Priority 3 assistant/provider restrictions and offline qualification are in `docs/priority3/`; the Priority 4 and 4R results are in their reports, protocols and freezes; Priority 5 and 5R quality-evidence implementation and restrictions are in `docs/priority5/` and `docs/priority5r/`. In particular, the Priority 5R integration report identifies a historical source-integrity reproducibility limitation involving an ignored manifest and CRLF versus LF; it is not an invitation to relax that guard.

## Current path and method identities

`backend/app/main.py:541` exposes `GET /api/ecg/{record_id}/delineation`; it reads the owner-scoped saved analysis and arrays, validates region bounds, and explicitly passes `method="dwt_cwt_onset"`. The Python function's own default is `dwt`, so the API choice must not be inferred from the function signature. The route is additive and the response identifies method/version, lead, sampling rate and its provenance, coverage, region and original coordinate rule. `experimental: true` and `clinically_validated: false` are explicit (`backend/app/processing/delineation.py:627`).

The method registry (`backend/app/processing/delineation.py:15`, `:44`) implements DWT, full CWT and prominence, plus `dwt_cwt_onset`, `dwt_cwt_agreement` and `dwt_prominence_guarded`. The selected hybrid takes DWT landmarks and replaces QRS onset with a valid CWT boundary candidate; otherwise it falls back to DWT. CWT uses NeuroKit2's private boundary helper pinned to version 0.3.0, with a support window of `int(0.1*fs)+100` samples. The agreement variant keeps DWT when CWT and DWT differ by at most 8 ms. The offline guarded prominence variant uses development-frozen per-landmark agreement limits, candidate bounds and ordering checks. Its candidate thresholds came from development comparisons; it is not a promoted method. Full CWT and prominence can be invoked for research. The error text listing valid method names omits `dwt_prominence_guarded` although the registry accepts it; this is a messaging limitation, not evidence of execution failure (`delineation.py:570`).

The detector in `backend/app/processing/peaks.py` is the existing experimental Pan–Tompkins-inspired detector: QRS band, energy, adaptive threshold, refractory period and waveform extremum localization. This audit does not replace or alter it. `backend/app/processing/beats.py` forms R-aligned 250 ms before / 450 ms after morphology windows when complete, but delineation uses the qualified peaks, not these morphology window boundaries as its P/QRS/T landmarks. `backend/app/processing/qualified.py:194` reuses the original processing for wholly observed recordings; for partially observed input it independently filters and detects within each continuous observed span, maps samples back to source indices and retains span/channel identities. It does not concatenate disjoint spans.

## Landmarks, measurement, and qualification contracts

`LANDMARK_KEYS` maps P onset/peak/offset, QRS onset/offset, Q, S, and T onset/peak/offset from NeuroKit2 outputs; R comes directly from the qualified beat (`delineation.py:46`). Library output must have one element per supplied R peak or that landmark is marked unavailable, and bounds and local ordering are checked. These checks do **not** establish that an in-range, ordered point actually belongs to the correct physiological beat: the Priority 4R `sel104` candidate example demonstrates otherwise. A span requires two R peaks; a nonfinite span, inadequate boundary context, unavailable dependency or failed processing produces unavailable points and reasons. The delineator computes on a cropped continuous qualified-filtered span with neighboring same-span beats, restores `span.start + local_sample`, and maps `time_s = original_sample_index / fs`; indices and timestamps are not resampled (`delineation.py:242`, `:441`, `:646`). The span-boundary context uses `ceil(0.8 * median RR samples)`. Nonintegral library indices are converted with `int`; numerical grid accuracy beyond those operations is not established by code review.

| Measurement | Required endpoints |
|---|---|
| PR | P onset → QRS onset |
| QRS duration | QRS onset → QRS offset |
| QT | QRS onset → T offset |
| P duration | P onset → P offset |

Each is `(end_sample - start_sample) / sampling_rate * 1000`; missing/incomplete endpoints or nonpositive differences yield `null`, `unavailable` and reasons (`delineation.py:174`). There is no QTc calculation. Region summaries are medians of available beat-level values, report available/unavailable counts, mark partial coverage, and withhold combined medians when more than one observed span intersects the region (`delineation.py:526`). Full-record operation is the same region mechanism when the request defaults to recording duration; it is not an independently validated population estimate. Time selection uses ceil(start × fs) and floor(end × fs)+1 clamped to the recording, a half-open sample slice (`delineation.py:589`).

Source validity and eligible spans are defined in `backend/app/processing/validity.py`; only observed samples enter spans, while missing, invalid, interpolated and unknown samples are excluded with provenance and coverage reasons. Legacy analyses with unknown provenance cannot produce qualified delineation. Missing qualified arrays or peaks similarly cause unavailability. Filter padding failure marks the span unavailable (`qualified.py:194`). These mechanisms prevent known missing endpoints and impossible nonpositive intervals becoming numeric measurements; they cannot detect every physiologically implausible but ordered candidate, or prove scientific accuracy. Sampling-rate dependence of search windows and library operations, sparse beat contexts, missing waves and different morphologies require independent evaluation; synthetic safety tests do not prove clinical safety.

## Frontend and test surfaces

`frontend/components/ecg/ecg-viewer.tsx` requests a region-specific result only when its experimental switch is enabled, and places available landmark overlays on the original time axis. `frontend/components/ecg/delineation-panel.tsx` labels results experimental and not clinically validated, shows available region medians and per-beat measurements, displays null as unavailable and describes reasons. Its beat table shows the first 60 entries. `frontend/types/delineation.ts` carries the experimental flag, statuses, nullable coordinates/measurements, provenance and coverage. The assistant does not consume these measurements according to `docs/priority4r/closure/priority4r-closure-report-2026-11-03.md`.

Relevant existing tests include `backend/tests/test_delineation.py`, `test_delineation_api.py`, `test_measurement_validity.py`, `test_priority4_qtdb_evaluator.py`, `test_priority4r_comparison.py`, and `test_priority2r_phase3.py`; frontend tests include `frontend/tests/delineation.spec.ts` and `measurement-validity.spec.ts`. These test software contracts and selected simulated cases. Their results cannot substitute for a blinded dataset evaluation, and a numerical result marked complete can still be inaccurate.

## Source and dependency identities

SHA-256 below is the actual initial working-file byte representation (not normalized Git blobs). `ecg-viewer.tsx` is user-modified. Historical frozen method hashes and earlier result manifests must be interpreted under their own recorded identities, not replaced by current hashes.

| File | SHA-256 |
|---|---|
| `backend/app/processing/delineation.py` | `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f` |
| `backend/app/processing/validity.py` | `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db` |
| `backend/app/processing/qualified.py` | `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc` |
| `backend/app/processing/peaks.py` | `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987` |
| `backend/app/processing/beats.py` | `7cb1751ec2986521f5728f7e61035636c0c1038cf0b79116a45613f113897821` |
| `backend/app/main.py` | `fee67c07f36f7c89550ecd24ae9faefaca9f051b0f26d819a899616169c6d8bc` |
| `frontend/components/ecg/ecg-viewer.tsx` | `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` |
| `frontend/components/ecg/delineation-panel.tsx` | `9a98a00a9128a49a85284cd9c227dc010efe0b3230a824508d13fda27ea659e7` |
| `frontend/types/delineation.ts` | `260568c4e92630bf73520630d06e7878d0b03949e15c3165d8b2e10129a94f72` |
| `backend/tests/test_delineation.py` | `c7e9986a4ac460ce3d120f5250cf9757b7da7b7f0da3c3ad3758ab87afaf81fa` |
| `backend/tests/test_delineation_api.py` | `9752e460f6b995122507a66d14d26c2cf9d19a87fe02f7f1fe8a9b9898b32d30` |
| `backend/tests/test_measurement_validity.py` | `908fe041b79aa75274bccdb5e3786830cd3a0cd8178c634afd1358028a36e3a5` |
| `backend/research/priority4/benchmark_delineation.py` | `92d0258bfd14cb45c33af9d5cdc40f3700fc43e81b3c48a28890bf06b522c558` |
| `backend/uv.lock` | `c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da` |
| `backend/pyproject.toml` | `e1ab7793aae689421c62326da7829e5c44ef9f3bf760d3f2ddcd5431e3af6df3` |
| `frontend/package-lock.json` | `c7b83ec34044a9688e8c9177b33579cb42f2194802ced879da02566262858102` |
| `frontend/package.json` | `3e8efa71199b43e7d9631364af826d9bed9e5ea1e412766779742d5d4fcf8c59` |
| `docs/priority4r/final-qualification/qualification-report-2026-11-03.md` | `f2d1ea2bea2b81a037588534074bbaf6dbcd1b6ead171c34a79fc584f6db8946` |
| `docs/priority4r/closure/priority4r-closure-report-2026-11-03.md` | `37013b9f207877e6639b09be890b24e4ce44c359ccc4feb4b8de0310a925ad9a` |

The active backend virtual environment identified Python 3.13.14, NeuroKit2 0.3.0, NumPy 2.5.3, SciPy 1.18.1, WFDB 4.3.1, FastAPI 0.141.1 and pytest 9.1.1. `backend/pyproject.toml` pins NeuroKit2 0.3.0 and WFDB 4.3.1, and constrains other dependencies; the lock can contain platform/Python-specific alternatives, so these are environment observations rather than universal lock values. Runtime configuration and final check results are recorded in the Phase 6A verification report; no credentials or `.env` contents are recorded.
