# Phase 6D-A verification and preservation report

**Verification date:** 2026-11-05. **Dataset operations:** no ISP waveform archive download, extraction or scoring; no reserved LUDB waveform/annotation access; no new ECG accuracy comparison. All added reference-contract examples are synthetic.

## Repository baseline

- Verified closure baseline: `9490a7ee7a177d0668d69c878776b01f104c10ba`, commit subject `docs(ecg): consolidate phase 6c closure report`.
- Working branch: `codex/priority6-phase6da`, created from the verified closure commit in the clean `ecg-insight-6b-finalization` worktree. The actual final commit is the branch HEAD recorded by Git and reported in the execution handoff.
- Prior Phase 6C status remains `PHASE_6C_ENGINEERING_CLOSED_WITH_LIMITATIONS`; independent scientific evaluation remains `BLOCKED`; promotion remains `NOT_AUTHORIZED`.
- Original user worktree remains unmodified. Its `frontend/components/ecg/ecg-viewer.tsx` SHA-256 is `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9`. Its existing modified viewer and untracked Phase 6B artifacts were not staged or changed.
- The Phase 6D-A branch began clean; only the new `backend/research/priority6da/`, its synthetic test, and `docs/priority6/phase6da/` are intended changes.

## Evidence consulted

Local evidence read: Phase 6A evaluation protocol; Phase 6B-R LUDB/NeuroKit exposure and alternative-dataset reports; Phase 6C closure report; Phase 6C-R follow-up report, freeze and aggregate; Priority 4/4R closure evidence. Production delineator, peaks, validity, qualified processing and API sources were inspected by path; their baseline hashes and the new research source/test hashes are recorded in `source-integrity.json`.

Official public evidence consulted on 2026-11-05:

- [Zenodo ISP v2](https://zenodo.org/records/14679837), [v1](https://zenodo.org/records/11472366), and [versions/metadata API](https://zenodo.org/api/records/14679837/versions).
- [arXiv ISP paper](https://arxiv.org/html/2406.02711), including dataset description, stated experimental resampling, training/test use and endpoint definitions.
- [CC BY-ND 4.0 legal code](https://creativecommons.org/licenses/by-nd/4.0/legalcode).
- [Original Ningbo/Zhejiang data descriptor](https://www.nature.com/articles/s41597-020-0440-8), [2024 Zhejiang delineation publication](https://www.frontiersin.org/journals/cardiovascular-medicine/articles/10.3389/fcvm.2024.1341786/full), and [Figshare annotation metadata](https://api.figshare.com/v2/articles/14035196).
- [PTB-XL 1.0.3 PhysioNet record](https://physionet.org/content/ptb-xl/1.0.3/).

The Zenodo archives and Figshare annotation files were not downloaded. The original paper's 1,000-Hz experimental resampling was not treated as a native source rate. No external claims were independently reproduced from patient-level signals.

## Bounded exposure search

The current `backend/app`, `backend/research`, `backend/tests` and Git source history were searched for the literal ISP dataset identifier/DOI and `ISP` text. No use was found in those defined paths/history. This is `NO_PRIOR_USE_FOUND_IN_DEFINED_AUDIT`, not proof of universal non-exposure. The official ISP paper confirms its authors trained ECG-CODE on ISP and evaluated on an ISP test set; record identities and split were not published in the inspected source. NeuroKit2's LUDB exposure remains as previously established and is unchanged. The search did not certify all possible upstream DWT/CWT/R-detector literature or private developer use.

## Research-only contract and tests

Added `backend/research/priority6da/reference.py` and `backend/tests/test_priority6da_reference_contract.py`. The module represents explicit dataset/release/record/subject/lead/grid, source annotation, review, missingness, peak semantics and P/T-to-QRS association metadata. It validates ordered integer endpoints and bounds when grid length is known, disallows automatic association, rejects cross-record/lead/grid identities and duplicates, and requires an explicit transform with provenance/offset/scale/rounding before coordinate conversion. Annotation-grid indices and mapped source-signal indices are stored separately. Generic QRS markers remain distinct from anatomical Q/R/S. It does not read ECG files or calculate errors/intervals. The machine-readable [contract schema](reference-contract.schema.json) describes the serialized form; code validation adds cross-field checks.

Tests use synthetic metadata and synthetic indices only. The contract suite passed **18 tests**. The targeted compatibility suite passed **80 tests** across Phase 6B reference parsing, Phase 6B-R association, measurement validity and delineation. No test performs dataset scoring. Passing these tests verifies software behavior only, not dataset annotations or clinical truth.

`ruff check` on the modified research module and tests passed. `uv lock --check --offline` passed. JSON syntax validation passed for the reference schema, review-form schema, decision matrix and integrity inventory. `git diff --check` passed. The final focused compatibility run emitted four warnings: two pre-existing Starlette/httpx deprecation warnings and two NumPy runtime warnings in the intentional nonfinite measurement-validity fixtures; there were no test failures.

Early test runs exposed three fixture/implementation issues, all corrected before final verification. First, sample 99 is in the fixture's zero-based grid and was correctly accepted, so the invalid-boundary case was changed to -1. Second, an associated P/T reference without adjudication was correctly rejected at construction, so the test was changed to assert that rejection. A later contract test found the eligibility helper incorrectly treated an unannotated optional peak as a missing source index; the helper now requires source peak coordinates only when a peak was explicitly annotated. The source-rate expectation was updated to account for both annotation and source grids, and a test constructor typo was fixed. No scientific gate was relaxed. Ruff's initial `ValueError` versus `TypeError` feedback for invalid Python types was corrected; final Ruff is clean.

Verification used Python 3.14.4, NeuroKit2 0.3.0, WFDB 4.3.1, NumPy 2.5.3, SciPy 1.18.1 and pytest 9.1.1. `uv run --offline` created the ignored worktree-local `.venv` using the available locked environment/cache; `backend/pyproject.toml` and `backend/uv.lock` are unchanged. No dependency was added or upgraded in the lock.

This environment reports `core.autocrlf=true`; it was not changed. All 12 pre-existing production/frozen/dependency byte hashes and the 3 new research source/test hashes in [`source-integrity.json`](source-integrity.json) match exactly in the working tree. No prior frozen file is part of this change. For future reproduction of Phase 6C-R frozen byte identities, follow that historical freeze's `core.autocrlf=false` requirement. No frozen source or output was re-staged or rewritten here.

## Dataset and privacy checks

- No ISP archive or waveform data were acquired.
- No reserved LUDB waveform or annotation was opened.
- No independent scoring, model tuning or candidate promotion occurred.
- The author inquiry is an unsent draft.
- The contract schema, review-form schema, matrix and integrity inventory contain no patient-level data, raw ECG or actual reviewer decisions.
- No credentials or access tokens were added.
- No Windows users, credentials, permissions, dataset paths or backup rules were changed.

## Remaining limits

ISP v2 remains provisional. Record counts (475/499/530), distinct-subject/repeat-recording structure, overlap, native sample rate, units, lead-specific annotation meaning, manual/assisted workflow, reader independence, disagreement adjudication, uncertainty, P/T same-beat pairing, source-grid mapping, precise rights and separate custody are unresolved. External author, clinical, legal, statistical and custody decisions are still required. No independent evaluation is authorized.
