# XQRS Product-Integration Remediation Cycle — Final Development Report

Research-only results on previously exposed development data. No clinical claim, independent validation, production promotion, candidate lock, Phase 4, or Priority #3 was performed.

## A. Frozen integrity

The start freeze, source audit, unit contract, experiment plan, and plan seal passed hash checks. Protected source hashes all match the frozen snapshot. The installed WFDB source is `ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a`; the unchanged evaluator is `dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49`. The prior sealed baseline was 457/457 backend tests and 38/38 frozen-evaluator tests. Current backend suite: `474 passed, 0 failed; complete backend suite`.

## B. Installed XQRS source

WFDB 4.3.1 `wfdb.processing.XQRS`, exact installed source, default configuration `{"hr_init": 75, "hr_max": 200, "hr_min": 25, "qrs_thr_init": 0.13, "qrs_thr_min": 0, "qrs_width": 0.1, "ref_period": 0.2, "t_inspect_period": 0}`. No detector parameter was changed. The faithful default matrix was reused from the sealed architecture study because the installed source/evaluator hashes still match the experiment plan.

## C. Input-unit contract

The detector receives calibrated mV: mV identity; µV × 0.001; V × 1000; ADC counts only with explicit offset and mV/count calibration. Unknown or uncalibrated input is unavailable as `xqrs_units_unknown`; no waveform normalization or inferred gain is allowed. The eligible sampling-rate intersection is 50–10,000 Hz, with the XQRS 5–20 Hz filter requiring fs > 40 Hz and actual numerical-filter success.

## D. Initialization

Across 13,296 learn=True span invocations, 2303 learned an initialization, 10567 used WFDB’s default fallback, 16 flat spans skipped initialization, and 410 spans were unavailable before detector initialization for insufficient numerical context. Fallback behavior is therefore material and must be surfaced; it is not treated as learned or hidden. See `xqrs-full-initialization-audit.csv` and the duration figure.

## E. Boundary refractory root cause

The frozen trace contains 81/81 attributed misses with no accepted online QRS in the new span, while `last_qrs_ind` was the artificial origin value 0 in 80 rows and −1 in one row. Candidate peaks were 4–58 samples from span start (median 18), against the unchanged 72-sample refractory period at 360 Hz. Sixty-six had MWI energy above the unchanged threshold and were recovered by the causal correction; 15 also failed that threshold and remained misses. The corrected 200-pair sentinel is 167/200, versus 98/200 for faithful default. Remaining corrected-variant misses are adaptive-threshold rejections.

## F. Initial-state ablation

The only change is to skip the artificial refractory comparison while no accepted same-span QRS exists; the original refractory check resumes after the first accepted QRS. Amplitude threshold, learned/default initialization, filtering, RR adaptation, backsearch, and all configured parameters are unchanged. Full MIT-BIH changed from 214,041/3,673/4,947 (TP/FP/FN) to 214,055/3,680/4,933; the 592-gap matrix changed from 1,474,567/13,620/14,239 to 1,474,625/13,659/14,181. No fixed guard band was introduced.

## G. False positives

On the full MIT-BIH scored matrix, 3,680 false positives comprise 2,550 normal-path and 1,130 backsearch outputs; all were under learned initialization. The 592 repeated gap descendants contain 13,659 scored false positives, including 36 under default fallback. Same-side contexts contain 2,095 repeated-surface false positives (1,614 under fallback, 481 learned). NSTDB contains 6,626; these are exposed two-parent conditions, not population estimates. Unmatched detections are not assigned beat classes.

## H. Backsearch

WFDB-origin tags remain separate. In the full-record false-positive rows, 1,130 scored false positives came from backsearch and 2,550 from normal detection. The detector’s backsearch algorithm was not modified. Output activity excluded by the frozen flutter intervals is not counted as a scored false positive.

## I. Dominant-failure recovery

The exact frozen set has 8,920 below-threshold reference misses. The learn=False diagnostic recovered 6,377; the initial-state ablation recovered 6,497, leaving 2,423 unrecovered. The faithful default’s established result is 6,497 recovered. Record 104 remained a sentinel only and was not used to tune anything.

## J. Record 104

Record 104/channel 0: faithful default 2223/16/6; corrected variant 2223/17/6; learn=False diagnostic 2223/16/6. The frozen current result is 1,230/2/999. These are development-only results.

## K. Gap, boundary, context, and short spans

All 592 gap descendants and 200 paired boundary references completed with a fresh state for every observed span and no cross-gap state or samples. The corrected boundary result is 167/200, with 198/200 paired uninterrupted references matchable. Across the 188 unique boundary-case windows, scored FPs total 4,408 for faithful default and 4,421 for the correction. The 11,880-row context grid is the fixed 330 × 36 schedule; target matches were 10,964 versus 9,393 for faithful default, varying non-monotonically with pre- and post-context. All 330 28/28-sample contexts are unavailable from numerical filtering, explicitly represented; no context cutoff is inferred. The full context surface is in `xqrs-context-surface-summary.csv`.

## L. NSTDB

Across 336 channel-interval rows, corrected XQRS clean conditions scored TP/FP/FN 28,528/2/380; noisy conditions scored 21,181/6,624/1,091. On noisy intervals this is 1,643 more TP and 2,280 more FP than frozen current; noisy PPV is about 0.762. This adverse tradeoff remains visible and requires later review.

## M. Fiducial semantics

Native XQRS QRS fiducials remain event identity, timing, RR, and HR coordinates. Optional same-span local extrema are descriptive amplitude anchors and alternative fixed-window centers only; they are not anatomical R landmarks. Localization does not alter RR timing or delete native detections when localization is unavailable. The timing-difference figure is descriptive, not anatomical validation.

## N. Downstream measurements

Across 13,296 span rows, native detection measurement status was complete for 12,886 and unavailable for 410 due insufficient numerical context. Localization was complete for 12,870 and unavailable for 426; native detections were retained in all 16 rows where native detection succeeded but localization was unavailable. Morphology was complete for 1,677, partial for 8,208, and unavailable for 3,411. Paired row-wise numerical differences versus frozen current (repeated rows are not independent): native_median_rr_ms: median Δ 0 ms, p95 |Δ| 323 ms (n=5765); native_mean_hr_bpm: median Δ 0.0639 bpm, p95 |Δ| 24.9 bpm (n=5719); native_mean_amplitude_mv: median Δ -0.00145 mV, p95 |Δ| 1.08 mV (n=5839); native_complete_beats: median Δ 0 beats, p95 |Δ| 64 beats (n=5908); native_morphology_similarity: median Δ 0 similarity, p95 |Δ| 0.277 similarity (n=5492); localized_mean_amplitude_mv: median Δ 0 mV, p95 |Δ| 0.495 mV (n=5839). Full counts, units, and ranges are in `xqrs-candidate-measurement-status.json`. RR never crosses gaps, and beat morphology is not computed across gaps. No quality model gates QRS detections.

## O. Candidate

One research candidate, R2R-C03, is registered: faithful WFDB XQRS 4.3.1 default configuration with `learn=True`, plus the state-aware first-QRS refractory correction defined in Section F. Units, span reset, native timing coordinate, optional localization, fallback reporting, no-label inference, and known failure modes are explicit in `xqrs-candidate-input-contract.json` and `xqrs-candidate-registry.json`. It is not locked.

## P. Regressions and limitations

The correction still misses 33/200 boundary references. The learning fallback is common (10,567/13,296 calls). Noisy NSTDB has 6,624 FPs and lower PPV than frozen current. Context response is non-monotonic. Some short spans cannot be filtered numerically; morphology availability is often partial or unavailable. Dataset exposure, repeated descendants, and two-parent NSTDB prevent population or clinical generalization.

## Q. Tests, files, and protected hashes

Complete matrices and row counts are checked in `xqrs-integration-verification.json`; protected system hashes match the start freeze. Current regression checks: `{"backend_pytest": "474 passed, 0 failed; complete backend suite", "git_diff_check": "passed", "ruff": "passed; research/priority2r_xqrs_integration/study.py, report.py, tests/test_priority2r_xqrs_integration.py", "status": "passed", "targeted_frozen_evaluator_and_xqrs": "55 passed, 0 failed; tests/test_priority2_evaluation.py and tests/test_priority2r_xqrs_integration.py", "warnings": ["2 dependency deprecation warnings from Starlette/httpx/anyio", "2 existing NumPy RuntimeWarnings in nonfinite validity tests", "1 existing pandas DtypeWarning in QDB contribution test"]}`. Production detector, filters, Priority #1 validity and qualified processing, quality models, labels, splits, C01/C02, frozen evaluator, and validation quarantine remain unchanged.

## R. Final classification

READY FOR SECOND CANDIDATE-LOCK GATE

R2R-C03 has a faithful core with one causally supported, narrowly scoped integration correction; complete fixed-matrix tradeoffs; explicit physical units and status semantics; fresh-span behavior; native-fiducial timing; and separate localization. This is a recommendation to conduct a later candidate-lock gate only. No lock, independent validation, Phase 4, production promotion, or Priority #3 work occurred here.
