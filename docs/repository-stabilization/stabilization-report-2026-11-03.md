# Repository Stabilization — 2026-11-03

## A. Executive result

**REPOSITORY_STABILIZATION_COMPLETED**

The 116-entry starting worktree was classified and committed in three scoped source/evidence commits plus this final documentation-only commit. The worktree is clean. No historical scientific evidence was rewritten, no ignored dataset was staged, no remote push was made, and no external LLM request was made during stabilization.

Priority #4 and #4R code and evidence share the same delineation module, API route, viewer integration, and frozen comparison artifacts. Reconstructing separate historical P4-only and P4R-only intermediate code states from this final worktree would misstate the development history, so they were committed together as one integrated feature/evidence change. The P3 source-integrity helper was kept in a separate maintenance commit after its frozen P4R baseline was present.

## B. Starting repository state

- Branch: `master`
- HEAD: `358fa4ab68b114854257618ef323c92530f268fc`
- Status: 116 entries (`--untracked-files=all`): 15 modified tracked files, 101 untracked files, zero staged.
- The inventory matched the latest P4R audit's 112 entries plus exactly the four subsequently added closure files; no audit entry was missing.
- Ownership was assigned as follows: Priority #3 assistant/provider source and evidence; Priority #4/P4R delineation source, tests and research evidence; P3/P4R source-integrity maintenance; generated reports and evaluation outputs. No remaining changed file was unknown or unrelated.
- The current, ignored QTDB copy is at `backend/research/datasets/priority4_qtdb_1.0.0/` (318 files, 71,091,763 bytes). Its 105 `.hea`, `.dat`, and `.q1c` records had already passed the frozen published-manifest check. The dataset was preserved and not committed.

## C. Commit history

| Commit | Hash | Scope | Files | Verification |
|---|---|---|---:|---|
| `feat(ai): preserve priority 3 offline assistant improvements` | `20e6ad689abe2c3319f042aab4a26f22f4b2f643` | P3 deterministic wording, provenance/history compatibility, tests and P3 evidence | 59 | `test_provider.py` + `test_api.py`: 29 passed; included in final 105-test backend run |
| `feat(ecg): integrate experimental waveform delineation` | `808c6292920096fe904a500090b30dd4c12eda68` | Integrated P4/P4R validity-gated API, measurements, overlay, tests, reproducibility outputs and preserved qualification/closure evidence | 56 | Included in final backend, typecheck, lint and browser verification |
| `test(repo): pin authorized priority source baselines` | `204c618b1292cb0a5093e3dfe56b41f6b260b0bf` | P3/P4R source-baseline helper and protected-source regression | 2 | `test_priority2r_phase3.py`: 26 passed; included in final 105-test backend run |
| Documentation-only report commit | Its full hash is the final `HEAD` recorded in the stabilization handoff | This report | 1 | No application code changed |

The three independent-method prediction JSON files (about 9.7–9.9 MB each) were committed as evaluation outputs, not waveform data. The QTDB raw files remain ignored. No empty commits, rebases, amendments, resets, or history rewrites were used.

## D. Security audit

- Scanned proposed source and evidence paths for OpenAI-style keys, GitHub tokens, bearer credentials, and private-key blocks. **No matches.** The scan reported paths only and did not print credential values.
- No `.env` or credential file was staged. The historical P3 provider request/error artifacts contain sanitized failed-authentication evidence; their contents were preserved byte-for-byte.
- No patient-identifying or private ECG data was staged. The ignored QTDB copy is public research data; no raw waveform `.dat` files were added to Git.
- Ignored environments and data remain local: `backend/.venv/`, `backend/.venv-priority4/`, `frontend/node_modules/`, the QTDB copy above, and ignored synthetic Playwright results plus the isolated `backend/data/stabilization_e2e*` database/log artifacts. These are not in Git status and were not staged. The temporary local servers were stopped; ports 8000 and 3000 are no longer listening. I left the temporary database/logs intact; the execution tool rejected the optional recursive cleanup command, and no cleanup was needed for repository integrity.
- No paid API or other external LLM request was made. Browser tests used a local backend with the provider set to `demo` for the overlay check, then `none` for assistant fallback tests.

## E. Regression verification

- Backend post-commit focused suite (`test_delineation.py`, `test_delineation_api.py`, `test_measurement_validity.py`, `test_priority2r_phase3.py`, `test_provider.py`, `test_api.py`): **105 passed, 4 warnings**.
- Production processing/RR regression suite (`test_processing.py`): **33 passed, 2 warnings**.
- Frontend `npm run typecheck`: **passed**.
- Frontend `npm run lint`: **passed**.
- PQRST overlay Playwright test: **1 passed**. Workspace Playwright tests, including saved legacy history and deterministic assistant fallback: **10 passed**.
- `uv lock --check`: **passed**. The existing npm lockfile was not changed.
- `git diff --check`: **passed** on the final clean worktree; no staged changes remain.
- During selective staging, whitespace checks identified only intentional two-space Markdown hard breaks in six preserved qualification/report files. Those historical bytes were retained; no source-code whitespace errors were reported. The test runs themselves did not invoke an external provider.

The first browser attempt lacked local services and returned connection refused. After starting the documented local services, one workspace test initially reflected the deliberate `AI_PROVIDER=demo` setting rather than its no-provider expectation; it passed on the final `AI_PROVIDER=none` run. The overlay test passed with the local demo provider. No product change was made to address this environment setup.

## F. Scientific integrity

- **Priority #1:** `validity.py`, `qualified.py`, and `pipeline.py` hashes match the frozen protected-source identities. Excluded-sample/interpolation provenance behavior was not changed.
- **Priority #2/2R:** production peak/beats source hashes match the final qualification freeze; `test_processing.py` and protected-source tests passed. No detector selection or candidate behavior changed.
- **C03:** remains **RESEARCH-ONLY, NOT PROMOTED**.
- **Priority #3:** deterministic assistant/provider behavior and provenance/history support are committed. Qualification remains partial; real GPT-6 Luna verification remains deferred. No external request was made.
- **Priority #4/#4R:** API/UI default remains `dwt_cwt_onset`; Method C stays offline-only. The PQRST output remains experimentally labeled and isolated from assistant findings. Scientific classification remains **PARTIALLY QUALIFIED** and P4R engineering remains **PRIORITY_4R_ENGINEERING_CLOSED**.
- All 18 earlier P4/P4R evidence hashes and all eight final-qualification evidence hashes match their recorded identities. The commit process did not rerun or alter the frozen accuracy results or thresholds.
- No clinical diagnosis, QTc, ST interpretation, or arrhythmia behavior was introduced.

## G. Remaining work

- No tracked or untracked worktree files remain; no staged files remain. No ownership or security blocker remains.
- The ignored QTDB dataset, local dependencies, and isolated test artifacts remain untouched and outside Git. The three large prediction outputs are versioned as reproducibility evidence; raw waveforms are not.
- Real GPT-6 Luna verification remains a separately deferred Priority #3 activity requiring its own safe, authorized provider setup. Scientific qualification of P4R remains partial; this repository commit does not change that status.
- Nothing was pushed to GitHub. Remote push requires a separate instruction.

## H. Final Git state

- Branch: `master`
- Final HEAD: the documentation-only commit containing this report; its exact hash is the final Git hash in the stabilization handoff.
- Worktree: clean; staged-file count: zero.
- Repository status: ready for future development. The scientific qualifications and deferred verification states above remain in force.
