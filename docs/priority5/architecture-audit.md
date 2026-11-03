# Priority 5 architecture audit and starting freeze

Recorded 2026-11-03, before Priority 5 implementation. Starting branch `master`; HEAD `703387314106064a597c064b300224a029a1f0fd`; `git status --short --branch` returned only `## master` (no existing user changes). Feature branch: `feature/priority5-signal-quality`. No existing work or frozen research results will be rewritten.

## Existing path and reusable components

Upload/import selects and calibrates a channel in `app/importing.py`, then `app/processing/pipeline.py` analyzes original and filtered samples and stores arrays plus a versioned analysis via `app/storage.py`. `processing/validity.py` records observed/interpolated/missing/invalid/unknown sample intervals; `processing/qualified.py` uses observed spans for qualified measurements. Revisions switch atomically and older records receive explicitly unknown provenance where absent. The production R detector lives in `processing/peaks.py` and `beats.py`; `processing/delineation.py` supplies experimental PQRST with default `dwt_cwt_onset`. `ai/context.py` constructs deterministic assistant evidence.

Existing `app/quality` contains validity checks, Welch spectral ratios, detector agreement, morphology, flatline, clipping, configurable raw-signal windows, and separately marked experimental model inference. `/api/ecg/{id}/quality` and `/api/quality/methods` expose the existing system. The workspace uses a Plotly ECG viewer, quality panel, and separate print report; history uses immutable analysis revisions. The current quality windows are computed before structural `data_validity` is attached to analysis and do not themselves enforce sample-provenance exclusions. Their existing research model outputs and visualizations are not evidence of validated usability.

## Scientific constraints and implementation decisions

The historical BUT-QDB native class-3 baseline recall was approximately 5.33%; it is unsuitable as a usability gate. Subsequent Stage A development experiments use subject-held-out comparisons and show subject-specific failures despite high pooled results; no independent clinical validation follows. Dataset overlap, observation history, native target definitions, and frozen evidence must be preserved. A valid nonconstant vector is not proof of identifiable ECG. No clinical conclusions, classifier-based measurement eligibility, or unsupported 0–100 score will be introduced.

Implement a separate versioned, deterministic, provenance-aware quality-evidence representation in the existing quality route family. Reuse raw input, Priority 1 provenance, and established SQI definitions where applicable. Assess 10-second windows on the original sample grid; excluded or unknown provenance is never presented as observed, partial/short regions are explicit, and Stage A/B remain unable to determine without qualified evidence. Artifact indicators are qualified observations, not a causal diagnosis. Expose method, coverage, interval coordinates and uncertainty; obtain current revision on request rather than silently fabricating results for legacy data. Integrate a synchronized viewer timeline, panel and report while leaving measurement and assistant pipelines unchanged. Exact integration files are determined by the existing boundaries: quality module and typed API models/route, frontend workspace/viewer/panel/report, targeted tests, and Priority 5 documentation.

## Starting protected-source SHA-256

| Source | SHA-256 |
|---|---|
| `backend/app/processing/validity.py` | `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db` |
| `backend/app/processing/qualified.py` | `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc` |
| `backend/app/processing/pipeline.py` | `cc364769fe590b4ecdcc3329ddaac1165579e92bb73ea7d6141626e09ef86b0d` |
| `backend/app/processing/peaks.py` | `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987` |
| `backend/app/processing/beats.py` | `7cb1751ec2986521f5728f7e61035636c0c1038cf0b79116a45613f113897821` |
| `backend/app/processing/delineation.py` | `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f` |
| `backend/app/ai/context.py` | `109ca21ab5382419613f501936f788c1ba2e431b63c777363068883d60b7b506` |

## Research inventory

Tracked artifacts include `backend/research/models/butqdb-sqi-v2-research.json`, feature CSV and metadata, research training/evaluation scripts, and `docs/BUT_QDB_RESEARCH.md`, `docs/step7a*`, `docs/step8/` and Priority 2–4 frozen reports. Local ignored dataset inventory includes Challenge 2011, INCART, NSTDB, SVDB, Priority 2 and QTDB directories; dataset availability and provenance are further evaluated in `scientific-evaluation.md`. Archived evidence is not an untouched independent test simply because it is held out. No dataset or original label is modified.
