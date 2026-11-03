# Priority #4R — targeted delineation accuracy remediation

**Scientific classification: PARTIALLY QUALIFIED**  
**Use: experimental only; not clinically validated**

## Root-cause findings

### QRS onset

- The QTDB results do not indicate an R-to-reference beat-association failure: all 503 development and all 361 selected held-out q1c QRS intervals paired one-to-one with an existing qualified R peak. There were no duplicate or ambiguous matches. Record, annotation channel, WFDB sample rate, and annotation sample indices agree. The evaluator compares samples on the original 250 Hz grid.
- No sample-origin or crop-offset defect was found. The delineator subtracts the crop start from R peaks before calling NeuroKit2 and adds the same start to returned points. NeuroKit2 DWT resamples its waveform to 2000 Hz; returned point indices are scaled back by integer conversion, and 250 Hz is an exact 8:1 index mapping. Synthetic coordinate tests pass at 250 and 500 Hz.
- Source inspection identified a plausible algorithmic cause, supported by the development errors: NeuroKit2 DWT chooses QRS onset in the interval from its P-peak estimate to its Q-peak estimate, then selects a wavelet feature in that interval. In the development set, DWT QRS-onset error had a median signed bias of **−72 ms**, median absolute error **72 ms**, and p95 **168 ms**. QRS offset was closer (median absolute error 16 ms; p95 56 ms). This indicates onset localization, rather than R-beat matching, is the main QRS-boundary problem.
- NeuroKit2 CWT produced a more accurate QRS onset when it returned one, but only for 235/503 development beats (46.7% coverage; median / p95 absolute error 24 / 48 ms). Its public output shortened/misaligned the P/T landmark arrays on these cropped spans, so CWT was not suitable as a full delineator. A guarded CWT QRS-onset refinement with DWT fallback was therefore the narrow candidate.
- The repository filters with forward-backward `sosfiltfilt` / `filtfilt`; no causal filter group delay was found. The CWT comparison used the same qualified filtered signal and existing R peaks, so it isolates the boundary method while leaving preprocessing unchanged. Filter magnitude effects on morphology remain possible.

### PR interval

- PR coverage is primarily limited by P-onset availability and ordering checks. In the 471 eligible development annotations, baseline DWT P onset was unavailable 207 times: 179 were rejected by the existing landmark-order safeguard and 28 were missing from DWT. These exclusions were retained; validity and order checks were not weakened.
- An early DWT QRS onset can make an otherwise present DWT P offset appear to occur after QRS onset. The CWT onset correction reduced development P-onset unavailability from 207 to 162 without changing the DWT P estimate itself. On the reused held-out set, PR coverage increased by 8 intervals (217 to 225 of 330); most PR unavailability remains.

### QT interval

- QRS onset contributes to QT error, especially its median. In the DWT development beats with a qualified QT, QRS-onset absolute error had median / p95 76 / 168 ms, while T-offset error had median / p95 20 / 244 ms. Thus onset was the larger typical error and T offset contributes more to the extreme tail.
- The remediation does not change T onset or offset. On held-out data, T-offset coverage and errors remained 288/361, 28 ms median, and 256 ms p95. QT p95 remained 144 ms, while median error improved by 4 ms and coverage increased by 7 intervals. T-offset morphology and tail errors remain unresolved.

### Evaluation consistency

- The original q1c parser, selected-beat scope, same-lead identity, and one-to-one R-to-QRS matching rules were kept unchanged. All eligible QRS references matched; no reference intervals were invalid. The held-out selected records had zero excluded source samples, so this QTDB pass does not independently exercise invalid-gap exclusions. Synthetic invalid-region tests continue to cover that contract.
- Held-out qualified R peaks outside q1c's selected annotated intervals numbered 10,907. They are outside reference scope, not false positives. There were zero duplicate detections inside annotated QRS intervals, zero tied duplicates, and zero ambiguous overlaps.
- All 105 QTDB records use 250 Hz. This evaluation provides no independent validation at another rate. The manual annotations cover selected beats, not every beat.

## Changes implemented

- `backend/app/processing/delineation.py`: added `dwt_cwt_onset` as a narrow hybrid. The route retains all DWT landmarks and replaces only QRS onset when CWT returns an exactly R-aligned, finite, in-span point within the pinned implementation's search support, with that full observed context present. NeuroKit2 searches `int(0.1 * fs)` samples before R for its wavelet peak, then another 100 samples before that peak for onset; the final guard follows this code path (100 samples is not 100 ms). Otherwise it keeps DWT. CWT failures, missing values, shortened arrays, and edge cases fall back to DWT. Landmark ordering, validity gates, sample mapping, interval endpoint rules, and reason handling remain active.
- `backend/app/main.py`: the existing experimental delineation endpoint now selects the hybrid. The response schema is unchanged; R-peak detection and assistant inputs are unchanged.
- `backend/research/priority4/evaluate_qtdb.py`: added offline method selection, non-overwriting output paths, and optional per-beat signed-error / unavailable-reason diagnostics. Defaults preserve the original evaluation behavior. The previous protocol and result files were not overwritten.
- `backend/tests/test_delineation.py`: added method-selection, fallback, and real NeuroKit2 synthetic coordinate checks at 250 and 500 Hz.
- `backend/tests/test_delineation_api.py`: asserts the route selects the guarded hybrid.
- New evidence: [start freeze](priority4r-start-freeze-2026-11-03.json), [final held-out freeze](priority4r-heldout-final-freeze-2026-11-03.json), [development DWT baseline](priority4r-development-dwt-2026-11-03.json), [development CWT comparison](priority4r-development-cwt-2026-11-03.json), [final-window development hybrid](priority4r-development-hybrid-final-window-2026-11-03.json), and [final reused-heldout hybrid results](priority4r-heldout-hybrid-final-reused-2026-11-03.json). The earlier [narrow-window exploratory freeze](priority4r-heldout-freeze-2026-11-03.json) and [output](priority4r-heldout-hybrid-reused-2026-11-03.json) are preserved separately and are not the reported final result.

No timing offsets or clinical thresholds were tuned. The hybrid guard uses only the pinned NeuroKit2 CWT implementation's actual sample support and exact per-R array alignment. The production Pan-Tompkins detector was not changed; C03 remains research-only and NOT PROMOTED. Priority #1 validity sources and the Priority #3 assistant/provider implementation were left unchanged. The assistant does not consume these measurements. No paid API calls were made.

## Before / after evaluation

The final comparison uses the **same 12 previously observed held-out QTDB records and same 361 q1c QRS intervals** as Priority #4, from the [PhysioNet QT Database](https://physionet.org/content/qtdb/1.0.0/); q1c annotation scope is described in the [QTDB annotation documentation](https://physionet.org/files/qtdb/1.0.0/doc/node4.html). It is a **reused validation set**, not a new independent holdout. After the first exploratory P4R pass, source inspection found that the CWT onset search spans `int(0.1 * fs) + 100` samples, rather than 100 ms. That exploratory output remains preserved. The corrected implementation and record list were frozen before the final P4R run in [priority4r-heldout-final-freeze-2026-11-03.json](priority4r-heldout-final-freeze-2026-11-03.json). The corrected run produced the same aggregate metrics as the exploratory run on this selected sample; only the corrected run is reported below. Original values come from the preserved [Priority #4 held-out results](../priority4/priority4-qtdb-heldout-2026-11-03.json); matching definitions and eligible denominators are equivalent.

| Output | Eligible | Qualified original → remediated | Coverage original → remediated (difference) | Median absolute error, ms original → remediated (difference) | p95 absolute error, ms original → remediated (difference) |
|---|---:|---:|---:|---:|---:|
| PR interval | 330 | 217 → 225 | 65.8% → 68.2% (+2.4 pp) | 40 → 36 (−4) | 212.8 → 183.2 (−29.6) |
| QRS onset | 361 | 301 → 308 | 83.4% → 85.3% (+1.9 pp) | 60 → 56 (−4) | 200 → 176 (−24) |
| QRS duration | 361 | 272 → 279 | 75.3% → 77.3% (+2.0 pp) | 60 → 56 (−4) | 197.8 → 176.4 (−21.4) |
| QT interval | 361 | 258 → 265 | 71.5% → 73.4% (+1.9 pp) | 48 → 44 (−4) | 144 → 144 (0) |
| P-wave duration | 330 | 241 → 249 | 73.0% → 75.5% (+2.5 pp) | 36 → 36 (0) | 84 → 82.4 (−1.6) |
| P onset | 330 | 241 → 249 | 73.0% → 75.5% (+2.5 pp) | 12 → 12 (0) | 56 → 56 (0) |
| QRS offset | 361 | 302 → 302 | 83.7% → 83.7% (0 pp) | 8 → 8 (0) | 20 → 20 (0) |
| T offset | 361 | 288 → 288 | 79.8% → 79.8% (0 pp) | 28 → 28 (0) | 256 → 256 (0) |

There were **zero invalid reference intervals**, **zero unmatched q1c QRS beats**, and **zero source samples excluded** in this selected QTDB subset. Remediated endpoint unavailability was: QRS onset 53/361 (DWT landmark missing after CWT fallback), P onset 81/330 (74 order-inconsistent; 7 DWT missing), and T offset 73/361 (59 DWT missing; 14 order-inconsistent). Missing/unqualified required endpoints remain unavailable; none were assigned zero.

The development comparison was also record-separated and bounded to the frozen 16-record subset (503 q1c QRS intervals). DWT to hybrid changes were: QRS onset 448/503 → 497/503, 72/168 → 36/148 ms median/p95; PR 248/471 → 307/471, 48/138.6 → 40/108 ms; QRS duration 360/503 → 409/503, 72/180 → 52/164 ms; QT 334/503 → 373/503, 50/213.4 → 40/224 ms. QT coverage and median improved while its p95 worsened by 10.6 ms on development; this trade-off is retained in the report. T-offset predictions did not change. No parameters were tuned after observing held-out outcomes.

### Record-level held-out performance

Each metric cell shows qualified / eligible intervals and median absolute error in milliseconds, original → remediated. The linked result files retain p95 values, unavailable reasons, and complete record/channel metrics.

| Record / lead | QRS onset | PR interval | QT interval |
|---|---|---|---|
| sel16795 / ECG1 | 30/30, 96 → 96 | 1/30, 68 → 2/30, 66 | 30/30, 80 → 30/30, 80 |
| sel42 / ECG1 | 0/30, — → 0/30, — | 0/30, — → 0/30, — | 0/30, — → 0/30, — |
| sel46 / ECG1 | 29/30, 204 → 29/30, 176 | 27/29, 196 → 27/29, 172 | 19/30, 80 → 19/30, 88 |
| sel123 / MLII | 30/30, 110 → 30/30, 84 | 15/30, 76 → 17/30, 76 | 30/30, 86 → 30/30, 64 |
| sel16420 / ECG1 | 30/30, 76 → 30/30, 76 | 26/30, 112 → 26/30, 112 | 30/30, 34 → 30/30, 34 |
| sele0303 / V2-V3 | 30/30, 60 → 30/30, 60 | 23/30, 68 → 23/30, 72 | 30/30, 30 → 30/30, 30 |
| sel307 / ECG1 | 30/30, 4 → 30/30, 16 | 30/30, 12 → 30/30, 26 | 30/30, 10 → 30/30, 12 |
| sele0136 / D3 | 30/30, 4 → 30/30, 8 | 30/30, 18 → 30/30, 22 | 29/30, 72 → 29/30, 68 |
| sel883 / ECG1 | 30/30, 8 → 30/30, 8 | 29/30, 24 → 29/30, 24 | 0/30, — → 0/30, — |
| sel14046 / ECG1 | 31/31, 36 → 31/31, 20 | 17/31, 40 → 22/31, 24 | 29/31, 28 → 29/31, 32 |
| sel221 / MLII | 1/30, 136 → 8/30, 52 | 0/0, — → 0/0, — | 1/30, 152 → 8/30, 30 |
| sel33 / ECG1 | 30/30, 12 → 30/30, 12 | 19/30, 28 → 19/30, 28 | 30/30, 54 → 30/30, 54 |

Record-level behavior is not uniformly improved. For example, sel46's QT median/p95 worsened from 80/161.6 to 88/220 ms, while sel307's QRS-onset median worsened from 4 to 16 ms. Gains are concentrated in records where DWT onset estimates were early or unavailable; sel42 remains unavailable. This is why the aggregate improvements do not justify promotion beyond experimental use.

## Regression results

- Backend focused suite: **126 passed**, 1 deselected, 4 warnings. It covered delineation and API behavior, synthetic landmark/index and rate tests, invalid regions/missing endpoints, Priority #1 measurement validity, processing/RR behavior, saved-analysis/API compatibility, assistant provider behavior with `AI_PROVIDER=none`, and Priority #2R/C03 tests.
- The first run also executed `test_protected_source_and_models_unchanged` and failed its archived Priority #2R hash assertion for `backend/pyproject.toml` (expected `75d1dce2…`, actual `e1ab7793…`). The actual hash matches the P4R start freeze, so this is the pre-existing Priority #4 NeuroKit2 dependency edit, not a P4R change. The focused run deselected only this stale cross-priority hash assertion; no source was reverted or rewritten.
- Frontend TypeScript typecheck passed. Playwright `tests/delineation.spec.ts`: **1 passed** with isolated local backend/frontend servers; the overlay control and measurement panel remain functional.
- Ruff checks passed. `uv lock --check --directory backend` passed. `git diff --check` passed. Local servers were stopped. No paid LLM/API calls occurred.

## Limitations

- The final held-out comparison reuses already-observed records. It is not independent validation and does not support a new qualification claim. The initial exploratory output is not presented as an independent or final evaluation.
- The held-out set is 12 records from one 250 Hz database, with q1c labels for selected beats. Sampling-rate robustness beyond 250 Hz has synthetic implementation checks only.
- QRS onset remains unavailable on 53/361 annotated beats; sel42 has no qualified QRS-onset results. PR/QT coverage remains partial.
- T offset remains a material QT tail limitation (p95 absolute timing error 256 ms where the endpoint is qualified). CWT does not improve P/T boundaries in this implementation.
- The hybrid runs a second delineation pass per requested region. The development harness took 38.9 s for DWT versus 67.4 s for the hybrid across the same 16 channels. The existing viewer debounces requests and the backend caches a small number of regions, but production latency was not independently benchmarked.
- The QTDB sample contained no excluded source samples, so external-reference performance under real invalid gaps is not measured here. Existing validity gates and synthetic exclusion regressions remain active.
- No clinical timing threshold was defined. Results remain experimental, with no diagnosis, QTc, ST, arrhythmia, or assistant integration.

## Final repository state

- Git HEAD remained `358fa4ab68b114854257618ef323c92530f268fc`.
- The P4R start freeze records 79 pre-existing dirty worktree entries and source hashes. Priority #1 validity, qualified-span, pipeline, and peak sources and the C03 candidate source hash remain unchanged. The original Priority #4 protocol, development/held-out results, report, and earlier P3 evidence were not overwritten.
- P4R code changes: `backend/app/processing/delineation.py`, `backend/app/main.py`, `backend/research/priority4/evaluate_qtdb.py`, `backend/tests/test_delineation.py`, and `backend/tests/test_delineation_api.py`. P4R evidence includes both freezes, DWT/CWT comparison outputs, the final-window development result, the exploratory output, the final reused-heldout result, and this report under `docs/priority4r/`.
- The shared worktree remains dirty and uncommitted: 89 status entries at final audit, retaining all 79 entries present at P4R start and adding 10 P4R evidence files. Previous Priority #3/#4 work remains intact.
