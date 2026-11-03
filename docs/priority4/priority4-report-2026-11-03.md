# Priority #4 — waveform delineation and measurements

**Classification: PARTIALLY QUALIFIED**

The feature is implemented for experimental use in the ECG viewer. It reports validity-gated P/QRS/T landmarks and beat-level PR, QRS duration, QT, and P-wave duration where their required endpoints are available. The assistant does not consume these measurements. The capability is not clinically validated.

## Preserved repository state

- Starting and final Git HEAD: `358fa4ab68b114854257618ef323c92530f268fc`.
- The Priority #4 starting freeze records the pre-existing worktree, test inventory, and protected-source hashes in [priority4-start-freeze-2026-11-03.json](priority4-start-freeze-2026-11-03.json). Those earlier Priority #3 files and evidence were retained.
- Priority #1 validity and interpolation provenance code is unchanged. Priority #2 detector research remains unchanged. C03 remains research-only and NOT PROMOTED; production stays on Pan-Tompkins. The Priority #3 assistant is still partially qualified, and real GPT-6 Luna verification remains pending.
- No paid API requests were made. Assistant tests ran with the provider disabled or mocked.

## Implementation

The backend uses NeuroKit2 `ecg_delineate(method="dwt")`, pinned to version 0.3.0. It passes the existing qualified R-peak samples and qualified filtered signal. It does not add or substitute an R detector. Each request is limited to its selected region; the delineator includes up to one neighboring qualified R beat on each side from the same observed span. It uses the existing filtered sample coordinates and does not bridge spans, interpolate, or filter a second signal.

Every landmark includes original sample index, time in seconds, amplitude values for the existing viewer stages, status, and an unavailable reason. A point outside its continuous qualified span is unavailable. Intervals are calculated in milliseconds only when both required endpoints are complete and ordered. A region spanning multiple observed segments does not receive a combined median. Missing and historical validity provenance returns unavailable results.

The additive API is `GET /api/ecg/{record_id}/delineation`. Historical analysis schemas and storage were not changed. There is no QTc, ST interpretation, diagnosis, arrhythmia classification, or assistant integration.

## Independent reference evaluation

Reference: [PhysioNet QT Database 1.0.0](https://physionet.org/content/qtdb/1.0.0/). Its `.q1c` files contain annotator 1 second-pass manual annotations for selected beats. The 105 source records include 105 `.q1c` files. All 105 `.hea`, `.dat`, and `.q1c` files and the record list were verified against the published SHA-256 manifest. The ignored local acquisition is summarized in [priority4-qtdb-acquisition-2026-11-03.json](priority4-qtdb-acquisition-2026-11-03.json).

The frozen record split assigns 72 records to development and 33 to held-out evaluation by the first byte of `SHA256("qtdb-1.0.0:" + record_name)`. To bound this pass, the protocol addendum selected 16 development and 12 held-out records using a second name-only hash. No parameter tuning was performed. The held-out source, subset, code hashes, and DWT method were frozen before the held-out run in [priority4-qtdb-heldout-freeze-2026-11-03.json](priority4-qtdb-heldout-freeze-2026-11-03.json).

Repository detections were paired one-to-one only when an existing qualified R sample fell inside a same-channel q1c QRS onset-to-end interval. All 503 development and 361 held-out reference QRS intervals had a matching qualified R sample. Other repository R detections fall outside q1c’s selected-beat scope; they were counted as outside scope and not treated as false positives. Landmark coverage is qualified predictions divided by eligible q1c annotations. Timing summaries use matched, annotated landmarks with qualified predictions. No timing threshold was set.

The table reports coverage, median absolute timing error, and 95th-percentile absolute timing error. Timing errors are milliseconds on the original 250 Hz grid. “Eligible” is the count of explicit expert annotations or reference intervals with the required endpoints.

| Output | Development eligible | Coverage | Median / p95 error (ms) | Held-out eligible | Coverage | Median / p95 error (ms) |
|---|---:|---:|---:|---:|---:|---:|
| P onset | 471 | 56.1% | 34 / 68 | 330 | 73.0% | 12 / 56 |
| P peak | 471 | 56.1% | 8 / 47.4 | 330 | 73.0% | 8 / 24 |
| P offset | 471 | 56.1% | 16 / 76 | 330 | 73.0% | 20 / 76 |
| QRS onset | 503 | 89.1% | 72 / 168 | 361 | 83.4% | 60 / 200 |
| QRS offset | 503 | 82.3% | 16 / 56 | 361 | 83.7% | 8 / 20 |
| T onset | 244 | 62.3% | 80 / 173.8 | 181 | 77.3% | 38 / 84 |
| T peak | 503 | 74.4% | 8 / 200 | 361 | 79.8% | 8 / 175.8 |
| T offset | 503 | 74.4% | 20 / 244 | 361 | 79.8% | 28 / 256 |
| PR interval | 471 | 52.7% | 48 / 138.6 | 330 | 65.8% | 40 / 212.8 |
| QRS duration | 503 | 71.6% | 72 / 180 | 361 | 75.3% | 60 / 197.8 |
| QT interval | 503 | 66.4% | 50 / 213.4 | 361 | 71.5% | 48 / 144 |
| P-wave duration | 471 | 56.1% | 48 / 102.8 | 330 | 73.0% | 36 / 84 |

The development subset covered lead names CM5, D3, ECG1, MLII, and V4. The held-out subset covered D3, ECG1, MLII, and V2-V3. QTDB headers specify 250 Hz for all 105 records, so the independent reference did not test sampling-rate variation. Synthetic known-landmark tests exercised the actual DWT adapter at 250 and 500 Hz; those tests are implementation checks, not independent validation. q1c does not provide matching Q-peak or S-peak annotations, so those detections were not scored.

Full per-record metrics, coverage counts, processing errors, and code hashes are preserved in [development results](priority4-qtdb-development-2026-11-03.json) and [held-out results](priority4-qtdb-heldout-2026-11-03.json). Both subsets completed with zero processing errors. Results are descriptive for this bounded sample and establish no clinical accuracy threshold.

## Regression and interface checks

- Backend: 96 targeted regression tests passed, including actual NeuroKit2 DWT synthetic cases at 250/500 Hz, missing landmarks, span-edge behavior, invalid-region exclusion, disjoint spans, region summaries, and the additive route. The broader set includes Priority #1 measurement validity, existing processing/RR behavior, assistant-provider grounding, and saved-analysis/API compatibility. Four existing deprecation/runtime warnings were emitted.
- A subsequent Priority #4 focused run passed 15 tests, including the 500 Hz synthetic fixture and q1c parser/matcher tests.
- Frontend: TypeScript typecheck passed. The Playwright overlay test passed: enabling the switch displays waveform markers and interval values; disabling it removes the experimental panel and marker traces.
- Ruff checks passed for all changed backend and evaluation files.

The UI offers a **PQRST overlay** switch alongside the existing R-peak switch. Markers use the selected signal-stage amplitudes and original sample times. The panel labels the results experimental, shows region medians and beat-level measurements, and explains unavailable endpoints. The panel states that results are not clinically validated and are not used in assistant findings.

## Remaining limitations

- The independent sample covers 28 records from one 250 Hz database and one manual annotator. The q1c annotations cover selected beats, not every beat.
- Landmark availability is partial. Held-out PR coverage was 65.8%; held-out QRS onset median and p95 errors were 60 ms and 200 ms; held-out QT median and p95 errors were 48 ms and 144 ms. No clinical acceptability threshold was defined.
- Q and S peak timing has no matching manual q1c reference. T onset is scored only where q1c explicitly labels it.
- Performance at sampling rates other than 250 Hz has only synthetic implementation coverage. Lead and waveform diversity beyond the selected records remain unmeasured.
- Experimental outputs are absent for legacy records without source-level sample validity, unavailable qualified spans, insufficient R-peak context, missing library landmarks, and invalid endpoint order.

The feature remains **PARTIALLY QUALIFIED** for experimental UI use only. It is not presented as clinically validated.
