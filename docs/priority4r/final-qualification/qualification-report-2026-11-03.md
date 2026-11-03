# Priority #4R Final Qualification Report

**Classification: PARTIALLY QUALIFIED**

The experimental delineation feature is implemented and integrated. The frozen zero-degradation research gate against the existing experimental hybrid did not pass, so this result does not qualify the method as a validated measurement system. No clinical accuracy threshold or claim is made.

## Dataset and protocol

- The independent QTDB set contains 77 record-separated records, 77 selected annotation channels, 23,249 q1c boundary annotations, nine lead labels, and 250 Hz sampling throughout. It excludes the 28 records used in earlier Priority #4/#4R evaluations. The evaluator had 2,759 selected q1c QRS intervals with eligible QRS-onset annotations.
- q1c contains audited expert waveform boundaries for selected beats, not every beat in every record. Matching rules, signal processing, production R peaks, method hashes, protocol, and record list were frozen before prediction scoring.
- Record-cluster bootstrap: 10,000 replicates, seed 20261103.

## Final method results

| Output | Eligible | Qualified | Coverage | Mean signed error (ms) | Median absolute error (ms) | P95 absolute error (ms) |
|---|---:|---:|---:|---:|---:|---:|
| p onset | 2,393 | 2,350 | 98.2% | +14.2 | 20.0 | 92.0 |
| p peak | 2,393 | 2,350 | 98.2% | -6.5 | 8.0 | 96.0 |
| p offset | 2,393 | 2,350 | 98.2% | -5.3 | 12.0 | 88.0 |
| qrs onset | 2,759 | 2,728 | 98.9% | +14.3 | 12.0 | 64.0 |
| qrs offset | 2,759 | 2,728 | 98.9% | -12.3 | 12.0 | 92.0 |
| t onset | 987 | 981 | 99.4% | +52.7 | 52.0 | 188.0 |
| t peak | 2,678 | 2,609 | 97.4% | +15.0 | 8.0 | 128.0 |
| t offset | 2,678 | 2,609 | 97.4% | -10.4 | 20.0 | 112.0 |
| pr | 2,393 | 2,350 | 98.2% | +0.5 | 28.0 | 108.0 |
| qrs duration | 2,759 | 2,728 | 98.9% | -26.7 | 20.0 | 120.0 |
| qt | 2,678 | 2,609 | 97.4% | -24.0 | 28.0 | 130.4 |
| p duration | 2,393 | 2,350 | 98.2% | -19.5 | 32.0 | 108.0 |

## Comparison with the existing hybrid

| Interval | Coverage change (pp), 95% CI | Median-error change (ms), 95% CI | P95-error change (ms), 95% CI |
|---|---:|---:|---:|
| pr | +18.5 [+11.5, +25.8] | -20.0 [-28.0, -12.0] | -24.0 [-48.0, +28.0] |
| qrs duration | +12.4 [+6.3, +19.4] | -20.0 [-28.0, -12.0] | -4.0 [-44.0, +24.0] |
| qt | +16.5 [+10.5, +22.9] | -16.0 [-28.0, -8.0] | -81.6 [-120.4, -7.0] |
| p duration | +16.5 [+10.0, +23.5] | -16.0 [-20.0, -8.0] | +4.0 [-12.0, +48.0] |

Coverage-difference confidence intervals passed for all four intervals, and median-error confidence intervals passed for all four. The p95-error interval failed for PR, QRS duration, and P duration; QT passed. For scored landmarks, median-error uncertainty failed for QRS offset, T onset, and T peak. P95-error uncertainty failed for P onset, P peak, P offset, QRS offset, T onset, and T peak. The frozen criteria require these upper bounds to be at or below zero; point estimates that improved do not override the interval failures. All per-record deltas, signed errors, unavailable reasons, and bootstrap intervals are in `independent-comparison-2026-11-03.json`.

## Lead, validity, and missing-result behavior

- QTDB coverage spans CM2, CM5, D3, ECG1, MLII, V1-V2, V3, V4, and V5, all at 250 Hz. Full per-lead results for DWT, the existing hybrid, and the final method are in `independent-lead-stratified-summary-2026-11-03.json`.
- The selected QTDB evaluation spans had zero excluded samples. Unit tests cover exclusion of invalid samples, disconnected spans, sample/time mapping, endpoint ordering, missing endpoints, and interval rejection. The final method leaves missing results unavailable with reasons; it does not invent boundaries or replace unavailable values with zero.
- Across the 2,759 q1c QRS intervals, 2,728 R peaks matched and 31 remained unmatched; there were zero tied duplicate detections, duplicate detections inside annotated QRS intervals, or ambiguous overlaps. All three methods used identical R-peak samples and pairing counts. Unmatched and other beat-level details are retained in the result files.
- Among final-method unavailable results: 35 P-onset/PR/P-duration cases were rejected for `p_offset_after_qrs_onset`, eight were unmatched reference beats; 37 T landmarks were missing from the delineator and two were rejected for `t_onset_before_qrs_offset`.

## Performance

On the same 196.68-second sel308 ECG1 signal region at 250 Hz, seven cold-cache repetitions gave final vs hybrid median latency 4392.8 vs 12418.6 ms and nearest-rank p95 latency 4424.7 vs 12895.5 ms. Median peak working set was 307.3 vs 308.7 MB; p95 peak was 312.4 vs 312.7 MB. The paired performance gate passed on this single region; this is not a service-load benchmark.

## Integration and preservation

- Backend focused delineation, API, QTDB evaluator, and comparison tests: **33 passed**. Priority #1 validity, saved-analysis/API, provider isolation, and Priority #2 protected-source checks: **108 passed** with `AI_PROVIDER=none`.
- Frontend typecheck and oxlint passed; the PQRST overlay Playwright test passed (1/1). `uv lock --check` and `git diff --check` passed.
- Existing R-peak/RR behavior is preserved. Assistant paths do not consume the experimental delineation fields, and the assistant was not extended to assert PR/QRS/QT/PQRST values. No paid LLM calls were performed.
- C03 remains **RESEARCH-ONLY, NOT PROMOTED**. Priority #1 validity, qualified-span, and pipeline sources match the earlier P4R freeze. Earlier Priority #4/#4R evidence files were preserved and hash-checked.

## Limitations

- Independent accuracy is limited to selected q1c beats, one annotator, one selected channel per record, nine lead labels, and 250 Hz. It provides no independent accuracy evidence at other sampling rates or for unannotated beats.
- Timing-error tails remain material, especially T onset (median 52 ms, p95 188 ms) and QT (median 28 ms, p95 130.4 ms). NeuroKit2 also emitted nonfatal zero-prominence warnings during some records.
- The zero-degradation timing gate failed. Keep the capability marked experimental. QTc, ST interpretation, diagnoses, arrhythmia classifications, and assistant measurement claims remain out of scope. Any future tuning requires a new untouched reference set.

## Evidence

- `final-code-freeze-2026-11-03.json` — method, evaluator, comparison implementation, data, dependencies, protocol, and protected-source identities frozen before scoring.
- `independent-dwt-2026-11-03.json`, `independent-dwt-cwt-onset-2026-11-03.json`, `independent-final-dwt-prominence-2026-11-03.json` — full record/channel predictions and measures.
- `independent-comparison-2026-11-03.json` — paired 10,000-replicate cluster-bootstrap results and every per-record delta.
- `independent-lead-stratified-summary-2026-11-03.json`, `independent-run-integrity-audit-2026-11-03.json`, `independent-gate-evaluation-2026-11-03.json` — lead summaries and gate/source/R-peak audits.
