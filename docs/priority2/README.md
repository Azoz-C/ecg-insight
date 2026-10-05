# Priority #2 — frozen filter and beat-detector characterization

Decision: **REMEDIATION REQUIRED**, as a separately controlled future task. The unchanged detector has reproducible, substantial reference-beat misses in some observed records/channels, and new observed-span boundaries produce additional losses. This is an engineering characterization decision, not a newly invented numerical clinical acceptance criterion. **No filter, detector, eligibility, quality threshold, selection rule or guard band was changed.**

## Architecture and frozen baseline

The actual implementation was read in `app/processing/pipeline.py`, `preprocessing.py`, `filters.py`, `peaks.py`, `qualified.py`, `validity.py`, `features.py`, `beats.py`, and configuration models. Machine-readable detail, source hashes, actual coefficients and installed padding source are in [architecture.json](architecture.json).

Installed SciPy is **1.18.1**. Default preparation requires at least 3 seconds, <=2% nonfinite samples, individual nonfinite runs <=100 ms and no missing edge sample; interpolation retains the original grid. There is no amplitude normalization. Defaults are second-order 0.5 Hz Butterworth highpass followed by a Butterworth bandpass of prototype order 4 at 0.5–40 Hz (8 poles). Both use SOS `sosfiltfilt`. The optional notch is `iirnotch`, Q=30, 50 or 60 Hz, BA `filtfilt`, disabled by default. Odd reflection is the installed default. Actual padding lengths are 9 samples for baseline removal, 27 for the bandpass, 9 for optional notch, and 15 for the detector QRS band. Default qualified filtering needs **28 samples**, not 3 seconds. Padding is a numerical requirement, not an error-free duration or a guard.

The detector applies a second-order-prototype 5–18 Hz bandpass at 360 Hz, squared sample gradient, and a 120 ms moving mean (reflect mode). Candidates have 250 ms minimum separation. Eight-second threshold blocks use median + 0.25*(98th percentile−median), with a float-epsilon floor and support extended by half a block on either side. Refinement selects the largest absolute deviation from a local median within ±100 ms in the display-filtered signal. Returned locations are experimental extrema, not validated anatomical R landmarks. Existing code rejects extrema `<fs*0.25` or `>n-fs*0.25`; close refinements compete using candidate energy against energy at the previous refined index. Polarity handling is absolute deviation. There is no carried state; threshold origins reset at each span. The detector is nonlinear and has no single transfer function.

Priority #1 remains intact: each observed span is processed independently, original sample/channel/span coordinates persist, RR cannot cross gaps, and selections restrict parent detections without refiltering. Qualified processing catches only padding-related ValueErrors as `insufficient_filter_context`; other exceptions propagate. Beat segmentation uses complete −250/+450 ms windows and a mean template, with Pearson correlation when enough complete beats exist. It does not establish P/Q/S/T landmarks. RR plausibility and rhythm heuristics are unchanged and do not gate reference-beat scoring.

Before this package: **303 backend tests passed (5 existing warnings), 20 Chromium tests passed (0 failed/flaky/skipped)**; frontend typecheck, lint, optimized build and diff check passed. Backend lint revealed one pre-existing I001 import-order violation in `pipeline.py`, contrary to the handoff expectation. Only those imports were reordered; a source/AST integrity check verifies no executable statement or imported name changed. [Baseline checks](baseline-checks.json), [frozen file hashes](frozen-before.json).

## Data, inclusion and comparison

The official MIT-BIH Arrhythmia Database v1.0.0 contains 48 two-channel records from 47 subjects at 360 Hz, with cardiologist-reviewed reference annotations. Both stored channels were evaluated separately; **channel 0 was declared primary before outcomes**. Channels are not independent subjects. Records 201 and 202 share a subject according to the bundled official directory. These files were previously used in project research, so independent reference annotations do not imply a previously unseen development dataset. [Official MIT-BIH description](https://physionet.org/content/mitdb/1.0.0/).

Audited project ZIPs in `backend/training4` were reused, never modified. Every file in their bundled SHA256 manifests was verified again, and archive hashes match the prior audit. Read-only copies of root-level `.hea/.dat/.atr` files are in ignored `backend/research/datasets/priority2`. [Dataset manifest](dataset-manifest.json) records archive/file checksums and official version URLs. [Channel inventory](channel-inventory.json) records lead, stored order, physical units, gain, baseline, sampling rate and annotation source. All analyzed ECG channels have WFDB-calibrated mV units (WFDB default mV for omitted header unit, corroborated by the official directory). No Kaggle/mirror data or resampling was used.

The inclusion set is exactly `N L R B A a J S V r F e j n E / f Q ?`. All unusual beat classes remain eligible. Non-beat annotations are not beat references. Bracketed ventricular flutter intervals include both endpoint marker samples and are represented as half-open `[start,end+1)` exclusions; unmatched isolated flutter markers raise an evaluator error. Ordinary references/detections in these intervals are excluded from TP/FP/FN. Detector activity is descriptive only. [Inclusion counts](reference-inclusion.json), [flutter activity](flutter-activity.csv).

One-to-one, temporally ordered matching uses an inclusive **150 ms** tolerance (54 native samples). Within temporal compatibility components it maximizes match count, then minimizes total absolute offset; equal objectives resolve to lexicographically earlier reference/detection index pairs. Matching is separate within processable observed spans and outside flutter intervals. Duplicates cannot add TP. This deterministic specification is documented and tested; it is not a claim of identical implementation to `bxb`. A compatible `bxb` executable was unavailable, so that independent cross-check is **not measured**. The tolerance is a [WFDB benchmark convention](https://physionet.org/physiotools/wag/bxb-1.htm), not clinical timing acceptability, a guard band or EC57 compliance.

Sensitivity=TP/(TP+FN), PPV=TP/(TP+FP), F1=2TP/(2TP+FP+FN). Undefined ratios/timing values are null with explicit reasons. Offsets are detected sample minus reference sample. Full-record data are scored from sample 0 through n−1; no learning period or added edge exclusion is removed. The adapter invokes actual production preparation/filter/detector functions; the gap adapter calls actual `qualify_analysis`. It omits independent SQI/model computation, which cannot gate these samples. Tests compare its arrays/detections exactly with full `analyze` and qualified output.

## A. Baseline detector reliability

| channel | records | tp | fp | fn | sensitivity | ppv | f1 | absolute_offset_ms_p50 | absolute_offset_ms_p95 | absolute_offset_ms_p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 48 | 106419 | 63 | 3075 | 0.971916 | 0.999408 | 0.985471 | 2.77778 | 11.1111 | 63.8889 |
| 1 | 48 | 103243 | 1287 | 6251 | 0.94291 | 0.987688 | 0.96478 | 11.1111 | 86.1111 | 119.444 |
| both | 48 | 209662 | 1350 | 9326 | 0.957413 | 0.993602 | 0.975172 | 2.77778 | 58.3333 | 100 |

The “both” row repeats each record's reference beats across two channels and is not an independent population sample. There were **0 detector exceptions** and **0 zero-detection channels**. Core processing took 23.604 seconds across 96 channel runs, excluding loading, scoring, compression and quality inference. Timing quantiles condition on successful matches and therefore do not summarize missed beats.

| population | metric | records | mean | median | min | p25 | p75 | max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| primary_channel_0 | sensitivity | 48 | 0.972509 | 0.997144 | 0.551817 | 0.985415 | 0.999371 | 1 |
| primary_channel_0 | ppv | 48 | 0.999415 | 1 | 0.989172 | 0.999895 | 1 | 1 |
| primary_channel_0 | f1 | 48 | 0.984111 | 0.99856 | 0.710777 | 0.991712 | 0.999685 | 1 |
| channel_1 | sensitivity | 48 | 0.946659 | 0.988836 | 0.510998 | 0.965712 | 0.998115 | 1 |
| channel_1 | ppv | 48 | 0.987227 | 1 | 0.708597 | 0.994025 | 1 | 1 |
| channel_1 | f1 | 48 | 0.963415 | 0.994287 | 0.671708 | 0.97691 | 0.998843 | 1 |
| both_channels_per_record | sensitivity | 48 | 0.959584 | 0.987735 | 0.663621 | 0.95548 | 0.998171 | 1 |
| both_channels_per_record | ppv | 48 | 0.9933 | 0.999901 | 0.841266 | 0.99709 | 1 | 1 |
| both_channels_per_record | f1 | 48 | 0.97482 | 0.99363 | 0.795134 | 0.970573 | 0.998887 | 1 |

All 96 rows are in [per-record/channel metrics](baseline-record-channel.csv); [record metrics](baseline-record.csv) pool both channels per record explicitly. No beat-level or derivative-level confidence intervals are calculated. These are descriptive counts and record distributions, avoiding artificial precision from correlated beats/channels.

![Record metrics and denominators](record-performance.png)
![Matched timing distribution](timing-offsets.png)

## B. Beat-type behavior

Primary-channel strata (absent symbols stay unavailable):

| symbol | records | references | tp | fn | sensitivity |
| --- | --- | --- | --- | --- | --- |
| / | 4 | 7028 | 6162 | 866 | 0.876779 |
| ? | 0 | 0 | 0 | 0 | unavailable |
| A | 27 | 2546 | 2535 | 11 | 0.995679 |
| B | 0 | 0 | 0 | 0 | unavailable |
| E | 2 | 106 | 103 | 3 | 0.971698 |
| F | 17 | 803 | 783 | 20 | 0.975093 |
| J | 5 | 83 | 82 | 1 | 0.987952 |
| L | 4 | 8075 | 8058 | 17 | 0.997895 |
| N | 40 | 75052 | 74048 | 1004 | 0.986623 |
| Q | 6 | 33 | 27 | 6 | 0.818182 |
| R | 6 | 7259 | 7255 | 4 | 0.999449 |
| S | 1 | 2 | 2 | 0 | 1 |
| V | 37 | 7130 | 6206 | 924 | 0.870407 |
| a | 7 | 150 | 66 | 84 | 0.44 |
| e | 1 | 16 | 16 | 0 | 1 |
| f | 3 | 982 | 848 | 134 | 0.863544 |
| j | 5 | 229 | 228 | 1 | 0.995633 |
| n | 0 | 0 | 0 | 0 | unavailable |
| r | 0 | 0 | 0 | 0 | unavailable |

[Both-channel and individual-channel symbol results](beat-symbol.csv) retain all classes. On the primary channel, misses include 924/7,130 V references, 866/7,028 paced (`/`) references, 134/982 fusion-of-paced (`f`) references and 84/150 `a` references. The 150-reference `a` stratum spans seven records; the Q stratum has only 33 references. Support matters when interpreting these differences. Unmatched detections have no true reference morphology; class-specific FP/PPV is **unavailable**, rather than assigning false detections a guessed class. These are annotation strata, not diagnoses produced by the application.

## C. Channel dependence

The fixed primary-channel F1 ranges from 0.710777 to 1.000000. Absolute within-record F1 differences between stored channels have median **0.630803 percentage points** and maximum **26.655731 percentage points**. Stored channel 1 has its own full results; no best-channel substitution was made. The worst primary-channel examples are:

| record | channel | lead | tp | fp | fn | sensitivity | ppv | f1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 104 | 0 | V5 | 1230 | 2 | 999 | 0.551817 | 0.998377 | 0.710777 |
| 208 | 0 | MLII | 2412 | 2 | 543 | 0.816244 | 0.999171 | 0.898491 |
| 228 | 0 | MLII | 1704 | 5 | 349 | 0.830005 | 0.997074 | 0.905901 |
| 114 | 0 | V5 | 1650 | 3 | 229 | 0.878127 | 0.998185 | 0.934315 |
| 203 | 0 | MLII | 2701 | 11 | 279 | 0.906376 | 0.995944 | 0.949051 |
| 210 | 0 | MLII | 2548 | 2 | 102 | 0.961509 | 0.999216 | 0.98 |
| 201 | 0 | MLII | 1891 | 0 | 72 | 0.963321 | 1 | 0.981318 |
| 207 | 0 | MLII | 1796 | 1 | 64 | 0.965591 | 0.999444 | 0.982226 |

Lead-specific counts are in [lead strata](lead-strata.csv); differences mix lead orientation, morphology and record composition and do not establish causal superiority of a lead. Full paired record rows allow the channel gap to be inspected without treating channels as separate patients.

## D. Actual filter response

The default cascade has effective forward/backward order 20; optional notch raises that to 24. Magnitudes were computed from the coefficients returned by production `filter_signal`, combining stage transfer functions and squaring the single-pass magnitude. This describes the interior linear response, not finite-record edge transients or nonlinear detection. The −3 dB crossings below are interpolated against absolute unit gain, rather than assuming nominal cutoffs survive the cascade and double application.

| configuration | effective_order | minus_3_db_crossings_hz | at_0_5_hz_db | at_40_hz_db |
| --- | --- | --- | --- | --- |
| 250-default | 20 | [0.674321, 36.482887] | -12.0412 | -6.0206 |
| 250-notch50 | 24 | [0.674321, 36.442539] | -12.0412 | -6.07326 |
| 250-notch60 | 24 | [0.674321, 36.465329] | -12.0412 | -6.03807 |
| 360-default | 20 | [0.674198, 36.193687] | -12.0412 | -6.0206 |
| 360-notch50 | 24 | [0.674199, 36.155438] | -12.0412 | -6.07044 |
| 360-notch60 | 24 | [0.674198, 36.177863] | -12.0412 | -6.03604 |
| 500-default | 20 | [0.674144, 36.061742] | -12.0412 | -6.0206 |
| 500-notch50 | 24 | [0.674144, 36.024432] | -12.0412 | -6.06929 |
| 500-notch60 | 24 | [0.674144, 36.046625] | -12.0412 | -6.03525 |

At 360 Hz the default effective −3 dB passband is approximately **0.674198–36.193687 Hz**. The 0.5 Hz response is −12.0412 dB and 40 Hz is −6.02060 dB. Engineering rates 250/360/500 Hz come from existing tests/native data; no reference ECG was resampled. This does not establish medical appropriateness of a passband or detector validity outside 360 Hz. Full response grids, including single-pass magnitude, are in ignored `research/results/priority2/filter-response-*.csv.gz`.

![Implemented frequency responses](filter-response.png)

## E. Natural record edges

All references and detections retain exact start/end distances in samples and seconds. Primary-channel prespecified bins:

| group | lower_seconds | upper_seconds | references | misses | sensitivity | detections | false_positives | ppv | matched_abs_offset_p95_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| channel_0_start | 0 | 0.05 | 0 | 0 | unavailable | 0 | 0 | unavailable | unavailable |
| channel_0_start | 0.05 | 0.1 | 1 | 1 | 0 | 0 | 0 | unavailable | unavailable |
| channel_0_start | 0.1 | 0.25 | 13 | 13 | 0 | 0 | 0 | unavailable | unavailable |
| channel_0_start | 0.25 | 0.5 | 14 | 1 | 0.928571 | 13 | 0 | 1 | 27.2222 |
| channel_0_start | 0.5 | 1 | 32 | 0 | 1 | 32 | 0 | 1 | 35.2778 |
| channel_0_start | 1 | 2 | 63 | 0 | 1 | 63 | 0 | 1 | 5.55556 |
| channel_0_start | 2 | 5 | 175 | 1 | 0.994286 | 174 | 0 | 1 | 28.75 |
| channel_0_start | 5 | 10 | 308 | 4 | 0.987013 | 304 | 0 | 1 | 46.3889 |
| channel_0_start | 10 | 30 | 1216 | 39 | 0.967928 | 1178 | 1 | 0.999151 | 8.33333 |
| channel_0_start | 30 | unavailable | 107672 | 3016 | 0.971989 | 104718 | 62 | 0.999408 | 11.1111 |
| channel_0_end | 0 | 0.05 | 3 | 3 | 0 | 0 | 0 | unavailable | unavailable |
| channel_0_end | 0.05 | 0.1 | 0 | 0 | unavailable | 0 | 0 | unavailable | unavailable |
| channel_0_end | 0.1 | 0.25 | 9 | 9 | 0 | 0 | 0 | unavailable | unavailable |
| channel_0_end | 0.25 | 0.5 | 16 | 0 | 1 | 16 | 0 | 1 | 5.55556 |
| channel_0_end | 0.5 | 1 | 32 | 0 | 1 | 32 | 0 | 1 | 18.3333 |
| channel_0_end | 1 | 2 | 61 | 3 | 0.95082 | 58 | 0 | 1 | 9.30556 |
| channel_0_end | 2 | 5 | 189 | 3 | 0.984127 | 187 | 0 | 1 | 30.5556 |
| channel_0_end | 5 | 10 | 311 | 6 | 0.980707 | 305 | 0 | 1 | 13.8889 |
| channel_0_end | 10 | 30 | 1262 | 37 | 0.970681 | 1225 | 0 | 1 | 13.8889 |
| channel_0_end | 30 | unavailable | 107611 | 3014 | 0.971992 | 104659 | 63 | 0.999398 | 11.1111 |

Null upper bound denotes the final open-ended bin, not an undefined measurement. Sparse bins cannot establish a universal decay law. The existing 250 ms rejection is part of these measured outcomes. Exact raw/filtered values at the first/last 30 seconds are saved for every channel, together with the full filtered record. **Natural-edge waveform distortion accuracy is not measured**: neither a clean-waveform target nor continuation beyond the recorded endpoints is available. Raw-minus-filtered differences would combine intended filtering and distortion and are not treated as error ground truth. Detector error and matched timing versus edge distance are measured. No selection edge is treated as a new filtering boundary.

![Natural-edge detection and sparse support](natural-edges.png)

Supplemental engineering check: six 60-second deterministic sinusoid mixtures (250/360/500 Hz; two phase offsets) have an analytically known infinite-duration forward/backward target from the actual coefficient responses. Their design was saved before their own evaluation, after the principal dataset results; it is labelled supplemental, not retrospectively presented as part of the original perturbation design. This measures numerical finite-record edge error in **arbitrary signal units**, not ECG morphology accuracy. Parameters and declaration are in [engineering-edge-design.json](engineering-edge-design.json); every raw, filtered, target and signed-error sample is saved in `engineering-edge-*.csv.gz`. Below is the 360 Hz phase-0 result, restricted for display to each endpoint's nearest half of the record so the opposite edge does not masquerade as slow decay.

| side | lower_seconds | upper_seconds | samples | median_abs_error | p95_abs_error | max_abs_error |
| --- | --- | --- | --- | --- | --- | --- |
| start | 0 | 0.05 | 18 | 0.404471 | 0.443732 | 0.44611 |
| start | 0.05 | 0.1 | 18 | 0.353804 | 0.376826 | 0.379173 |
| start | 0.1 | 0.25 | 54 | 0.2503 | 0.317811 | 0.325586 |
| start | 0.25 | 0.5 | 90 | 0.0843157 | 0.16882 | 0.179464 |
| start | 0.5 | 1 | 180 | 0.0514463 | 0.0572733 | 0.0573394 |
| start | 1 | 2 | 360 | 0.0153448 | 0.0464464 | 0.0510088 |
| start | 2 | 5 | 1080 | 0.00130623 | 0.0102392 | 0.01432 |
| start | 5 | 10 | 1800 | 9.75957e-06 | 0.000314048 | 0.000396781 |
| start | 10 | 30 | 7200 | 5.00124e-12 | 1.89616e-07 | 6.93224e-07 |
| end | 0 | 0.05 | 18 | 0.389787 | 0.507999 | 0.509014 |
| end | 0.05 | 0.1 | 18 | 0.159487 | 0.251994 | 0.262661 |
| end | 0.1 | 0.25 | 54 | 0.155425 | 0.271607 | 0.280739 |
| end | 0.25 | 0.5 | 90 | 0.329502 | 0.344493 | 0.344684 |
| end | 0.5 | 1 | 180 | 0.0985052 | 0.266741 | 0.286457 |
| end | 1 | 2 | 360 | 0.0921502 | 0.157345 | 0.157971 |
| end | 2 | 5 | 1080 | 0.00753042 | 0.0569252 | 0.0585591 |
| end | 5 | 10 | 1800 | 7.00611e-05 | 0.00124247 | 0.00134673 |
| end | 10 | 30 | 7200 | 2.38642e-11 | 1.11297e-06 | 5.83802e-06 |

![Known-target engineering edge error](engineering-edges.png)

## F–G. New gap boundaries and distance behavior

[The sealed manifest](gap-manifest.json) contains **592** conditions over **8 parent records × 2 channels**: records 100, 106, 114, 122, 203, 213, 222 and 234, selected by evenly spaced positions in the sorted inventory. Full records are processed every time. Anchors are the 25th/50th/75th reference-index positions, never chosen by detector outcomes. Sampling limits repeated full-record compute/storage; it is not representative population sampling.

The 36-sample distance sweep places gaps before/after median anchors at 0,18,36,90,180,360,720,1800 samples from the adjacent observed endpoint. Length sweeps use 1,9,18,180,720 samples at a fixed 90-sample anchor distance; 36-sample cases already occur in the distance sweep. Included anchor samples, source-state equivalence and short islands are separate families. Only <=36-sample runs with <=2% total missing and intact record edges are labelled production-reachable, with actual `prepare_signal` enforcement. Accepted missing/invalid source samples become effective interpolated samples. Direct effective missing/invalid replay and longer gaps are research-only conditions, not claims about importer acceptance.

The original coordinate grid and observed waveform samples remain unchanged. Excluded samples become NaN only in a separate research copy; no gap closure, resampling or concatenation occurs. Per-reference rows include symbol/sample/time, exact new and parent-span endpoint distances, both match indicators and timing offsets, excluded/observed/processable flags, and span ID. Inside-gap references are reported separately, never FN. Unprocessable observed references are separately unavailable, never FN. All other processable references remain eligible, including at distance zero. Forty-eight state-replay comparisons require byte-identical qualified waveform/peak hashes against their controls.

| family | production_reachable | cases | parent_records | tp | fp | fn | excluded_references | unavailable_observed_references | lost_matches | gained_matches | shifted_matches |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| distance_sweep | True | 256 | 8 | 620066 | 1896 | 23812 | 26 | 0 | 906 | 706 | 6 |
| excluded_reference | True | 16 | 8 | 38750 | 120 | 1478 | 16 | 0 | 25 | 22 | 0 |
| length_sweep | False | 64 | 8 | 154978 | 484 | 5898 | 100 | 0 | 332 | 335 | 1 |
| length_sweep | True | 96 | 8 | 232649 | 720 | 8815 | 0 | 0 | 484 | 525 | 4 |
| short_span | True | 112 | 8 | 271255 | 819 | 10389 | 0 | 64 | 246 | 185 | 0 |
| state_equivalence | False | 32 | 8 | 77528 | 240 | 2960 | 0 | 0 | 92 | 84 | 0 |
| state_equivalence | True | 16 | 8 | 38764 | 120 | 1480 | 0 | 0 | 46 | 42 | 0 |

Counts repeat descendants of the same original signals. [Case metrics](gap-case-metrics.csv), [per-parent metrics](gap-record-metrics.csv), and [family metrics](gap-family-metrics.csv) preserve lineage. Paired lost/gained matches compare each eligible reference with the full-record detector. Threshold-window alignment changes throughout a split span, so not every distant detection change can be attributed solely to a local filter transient.

As a secondary count comparison, full-record detections were also rescored on the identical processable spans used by each perturbation. In the 256 distance-sweep cases, total FP changes from **1856** to **1896**, and FN changes from **23623** to **23812**. [Paired counts](gap-paired-counts.csv) retain every case. This comparison removes predictions within excluded/unavailable samples on both sides; it does not replace the full-record baseline match indicators.

Distance-sweep detector outcomes:

Across the 256 distance-sweep conditions, **0 of 200 processable references less than 250 ms from a new observed endpoint were matched**, compared with **190 of those 200** in full-record processing. This is a measured result for this fixed design, consistent with the existing edge rejection; it is not a proposed new exclusion rule. Distant outcomes also change, so a fixed local guard alone is not established by these observations.

| lower_seconds | upper_seconds | references | baseline_matched | matched_references | misses | lost_matches | gained_matches | shifted_matches | detections | false_positives | ppv | paired_shift_abs_p95_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0.05 | 56 | 53 | 0 | 56 | 53 | 0 | 0 | 0 | 0 | unavailable | unavailable |
| 0.05 | 0.1 | 54 | 52 | 0 | 54 | 52 | 0 | 0 | 0 | 0 | unavailable | unavailable |
| 0.1 | 0.25 | 90 | 85 | 0 | 90 | 85 | 0 | 0 | 2 | 0 | 1 | unavailable |
| 0.25 | 0.5 | 186 | 177 | 167 | 19 | 10 | 0 | 2 | 173 | 0 | 1 | 0 |
| 0.5 | 1 | 380 | 363 | 357 | 23 | 7 | 1 | 2 | 358 | 0 | 1 | 0 |
| 1 | 2 | 716 | 683 | 676 | 40 | 10 | 3 | 0 | 673 | 0 | 1 | 0 |
| 2 | 5 | 2268 | 2132 | 2115 | 153 | 17 | 0 | 2 | 2114 | 1 | 0.999527 | 0 |
| 5 | 10 | 3736 | 3545 | 3514 | 222 | 33 | 2 | 0 | 3525 | 16 | 0.995461 | 0 |
| 10 | 30 | 14750 | 14039 | 14026 | 724 | 51 | 38 | 0 | 14109 | 82 | 0.994188 | 0 |
| 30 | unavailable | 621642 | 599137 | 599211 | 22431 | 588 | 662 | 0 | 601008 | 1797 | 0.99701 | 0 |

Sensitivity uses reference distance; PPV uses detection distance. A matched pair may cross a reporting-bin boundary, so binwise F1 is unavailable rather than combining incompatible TP denominators. Whole-span and whole-case F1 use ordinary consistent event counts. These bins describe results; they are not proposed acceptance thresholds.

Filter error is perturbed minus full-record filtered value at the same observed, processable sample. Raw signed/absolute differences are in mV. Dimensionless absolute error divides by the full original channel's raw IQR; zero/nonfinite IQR yields unavailable normalization. Every compared sample and its exact sample/second distance are saved in `gaps/*-filter-errors.npz` with both physical and normalized errors.

| lower_seconds | upper_seconds | cases | samples_in_case_quantiles | median_case_p95_abs_mV | max_case_p95_abs_mV | maximum_absolute_mV | median_case_p95_normalized |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0.05 | 256 | 9216 | 0.172242 | 2.74397 | 2.82296 | 0.877582 |
| 0.05 | 0.1 | 256 | 9216 | 0.128711 | 2.32697 | 2.36102 | 0.656314 |
| 0.1 | 0.25 | 256 | 27648 | 0.106097 | 1.89881 | 2.00237 | 0.518355 |
| 0.25 | 0.5 | 256 | 46080 | 0.0716141 | 0.910515 | 1.04679 | 0.373137 |
| 0.5 | 1 | 256 | 92160 | 0.0420336 | 0.75924 | 0.846198 | 0.225691 |
| 1 | 2 | 256 | 184320 | 0.0282479 | 0.439415 | 0.446364 | 0.149724 |
| 2 | 5 | 256 | 552960 | 0.00839413 | 0.153111 | 0.171768 | 0.0461631 |
| 5 | 10 | 256 | 921600 | 0.000164615 | 0.00287255 | 0.00404056 | 0.000915121 |
| 10 | 30 | 256 | 3686400 | 1.02764e-07 | 1.47282e-06 | 1.85854e-05 | 5.54012e-07 |
| 30 | unavailable | 256 | 160861184 | 7.14669e-14 | 2.74669e-13 | 8.53428e-13 | 3.76939e-13 |

These are distributions of casewise quantiles, not a falsely labelled pooled 95th percentile. Actual per-case quantiles and raw samples remain available. Differences generally vary with boundary proximity and waveform context; the curves do **not** establish a universal negligible-error distance. The figure's symmetric-log linear region is display scaling only. **No guard band is justified or implemented by this experiment.**

![Gap filter differences](gap-filter-distance.png)
![Gap detector changes](gap-detector-distance.png)

## H. Short-span processing availability

| island_samples | cases | unavailable_islands | island_references | unavailable_references | evaluable_references | matched_references |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 16 | 16 | 16 | 16 | 0 | 0 |
| 9 | 16 | 16 | 16 | 16 | 0 | 0 |
| 15 | 16 | 16 | 16 | 16 | 0 | 0 |
| 27 | 16 | 16 | 16 | 16 | 0 | 0 |
| 28 | 16 | 0 | 16 | 0 | 16 | 0 |
| 90 | 16 | 0 | 16 | 0 | 16 | 0 |
| 180 | 16 | 0 | 16 | 0 | 16 | 6 |

These islands are created with two independently accepted 36-sample gaps. Structural coverage remains observed inside the island, even if filtering is unavailable. Lengths <=27 fail the current numerical padding requirement; >=28 can be filtered. Numerical processability does not promise detection: the existing detector's boundary rejection and window behavior still apply. [Availability rows](processing-availability.csv) preserve every observed span, status, reasons and actual exception detail. No added minimum-length policy was inferred.

## I. Official NSTDB noise stress

The official root-level derivatives of parents 118/119 use calibrated electrode-motion artifact at +24,+18,+12,+6,0,−6 dB. They were processed at native 360 Hz, both channels, with their supplied `.atr` files. Noise-only bw/ma/em are not scored as ECG reference records; no new noise mixing was performed. [Official NSTDB](https://physionet.org/content/nstdb/1.0.0/).

The documented schedule is initial 300 seconds clean, followed by alternating 120-second noisy/clean intervals, clipped to record end. Each full record was filtered once; intervals restrict scoring and create no new filter boundaries. Parent detections were rescored on the same derivative references and intervals for a paired comparator. [WFDB nst protocol](https://physionet.org/physiotools/wag/nst-1.htm), [exact interval manifest](nstdb-intervals.json), [reference alignment audit](nstdb-reference-alignment.json).

| channel | snr_db | parents | tp | fp | fn | sensitivity | ppv | f1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | -6 | 2 | 858 | 1251 | 998 | 0.462284 | 0.406828 | 0.432787 |
| 0 | 0 | 2 | 1227 | 1050 | 629 | 0.661099 | 0.538867 | 0.593758 |
| 0 | 6 | 2 | 1759 | 553 | 97 | 0.947737 | 0.760813 | 0.84405 |
| 0 | 12 | 2 | 1854 | 78 | 2 | 0.998922 | 0.959627 | 0.978881 |
| 0 | 18 | 2 | 1856 | 0 | 0 | 1 | 1 | 1 |
| 0 | 24 | 2 | 1856 | 0 | 0 | 1 | 1 | 1 |
| 1 | -6 | 2 | 1076 | 820 | 780 | 0.579741 | 0.567511 | 0.573561 |
| 1 | 0 | 2 | 1644 | 504 | 212 | 0.885776 | 0.765363 | 0.821179 |
| 1 | 6 | 2 | 1842 | 87 | 14 | 0.992457 | 0.954899 | 0.973316 |
| 1 | 12 | 2 | 1854 | 1 | 2 | 0.998922 | 0.999461 | 0.999192 |
| 1 | 18 | 2 | 1856 | 0 | 0 | 1 | 1 | 1 |
| 1 | 24 | 2 | 1856 | 0 | 0 | 1 | 1 | 1 |

Clean and initial-clean conditions are retained in [NSTDB pooled metrics](nstdb-pooled.csv). [Parent/channel metrics](nstdb-parent-channel.csv) include corresponding parent counts, while [interval metrics](nstdb-interval-metrics.csv) preserve every scheduled interval and full-record runtime. SNR is a documented perturbation level, not a quality label or a detector acceptance threshold. **Only two original parent records support these derivatives; they cannot establish population generalization.**

![NSTDB performance and reference support](nstdb-performance.png)

## J. Scope and limitations

This measures reference-beat detection at native 360 Hz and descriptive effects of frozen filtering/qualified boundaries. It does not validate diagnosis, arrhythmia classification, true R-landmark timing, waveform morphology fidelity, NN-labelled HRV, other populations/devices/rates, real-time acquisition, or universal clinical safety. MIT-BIH is a historical, selected cohort; channels share events, 201/202 share a subject, gap cases repeat signals, and NSTDB has only two parents. No inferential confidence intervals were calculated. No thresholds, cutoffs, refractory periods or gap distances were optimized. Class-specific false-positive attribution, clean-waveform natural-edge accuracy, `bxb` equivalence, and non-360-Hz clinical detector performance are **not measured**.

Flutter intervals total 143.036111 seconds across original records; activity across two channels totals 374 returned peaks. These are not scored as ordinary beats and do not establish accuracy in flutter/fibrillation.

## K. Remediation decision and preserved systems

**REMEDIATION REQUIRED.** In particular, record 104/channel 0 misses 999 of 2,229 ordinary reference beats while the full signal remains observed; broader channel/morphology limitations and paired gap-boundary losses are quantified above. The follow-up must establish a controlled scientific change and separate evaluation, preserving these results as its baseline. This decision does not nominate a replacement detector, select a new threshold, or infer a guard band from a plot or padding length. No remediation implementation is included here.

Production quality models, coefficients, features, labels, thresholds, dataset splits, SQIs and assistant provider/model configuration were not edited. Priority #1 provenance, original analytical results, gap-safe RR and parent-based selections remain unchanged. The sole existing production-file edit is import sorting in `pipeline.py`; source-body and imported-name equivalence are verified separately. Protected hashes and final tests are recorded below and in the machine-readable verification files.

## Reproduction, artifacts and verification

From `backend`, using the existing environment and audited caches:

```powershell
.\.venv\Scripts\python.exe -m research.priority2.prepare
.\.venv\Scripts\python.exe -m pytest -q tests/test_priority2_evaluation.py
.\.venv\Scripts\python.exe -m research.priority2.run baseline
.\.venv\Scripts\python.exe -m research.priority2.run responses
.\.venv\Scripts\python.exe -m research.priority2.run engineering-edges
.\.venv\Scripts\python.exe -m research.priority2.run gaps --workers 2
.\.venv\Scripts\python.exe -m research.priority2.run nstdb
.\.venv\Scripts\python.exe -m research.priority2.summarize
.\.venv\Scripts\python.exe -m research.priority2.verify
```

Preparation verifies identical frozen manifests on rerun. Gap execution resumes completed case outputs; verification checks completeness and source/data hashes. To perform a fully fresh repetition use a separate checkout/output copy; never overwrite the evidence with a tuned detector. Large raw arrays, original data and per-event gzip CSVs remain in ignored research directories; compact tables, plots, manifests and this report are versionable under `docs/priority2`. Every figure has underlying raw values and denominator tables. [Artifact inventory](artifact-inventory.json) lists checksums, sizes and roles; [reproducibility](reproducibility.json) records package versions/source hashes/stage timings.

Files added by this task are `backend/research/priority2/{__init__,evaluation,prepare,run,summarize,verify}.py`, `backend/tests/test_priority2_evaluation.py`, and the artifacts listed in `docs/priority2/artifact-inventory.json`. Existing `backend/app/processing/pipeline.py` has only the documented import-order correction. Other pre-existing working-tree changes belong to earlier tasks and were preserved. No test expectation or tolerance from Priority #1 was loosened.

Final checks:

```json
{
  "backend": {
    "passed": 341,
    "warnings": 5,
    "seconds": 95.66
  },
  "new_evaluator_tests": 38,
  "playwright": {
    "total": 20,
    "expected": 20,
    "unexpected": 0,
    "flaky": 0,
    "skipped": 0,
    "ok": true
  },
  "playwright_seconds": 248.845256,
  "backend_lint": "passed",
  "frontend_typecheck": "passed",
  "frontend_lint": "passed",
  "optimized_production_build": "passed",
  "git_diff_check": "passed",
  "protected_hashes": "See frozen-verification.json; 168/169 files byte-identical; pipeline imports reordered only",
  "existing_Priority1_test_files": "unchanged; included in full suites",
  "scope": "No production filter/detector/quality/selection behavior changed",
  "research_verification": {
    "status": "passed",
    "gap_cases": 592,
    "state_equivalence_checks": 48,
    "failure_reproductions": 4
  },
  "visual_review": "All eight scientific plots inspected; denominators included; sample-count axes use log scaling where necessary."
}
```

The initial evaluator test run caught an incorrect test-fixture annotation-array length (one extra symbol): 34 passed, 1 failed. The corrected evaluator then passed 35 tests. Two independent checks increased the suite to 37 evaluator tests and the full suite passed 340 tests. A later preparation rerun exposed tuple/list comparison after JSON serialization; canonical JSON comparison fixed the reload check without changing any sealed bytes, and a regression test raised evaluator coverage to 38. The preparation rerun then verified the same pre-evaluation design. Final full-suite results appear above. Scoring/production behavior was not altered to accommodate benchmark results.
