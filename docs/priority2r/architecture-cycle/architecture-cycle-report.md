# Priority #2R detector architecture remediation cycle

**Scope:** controlled, research-only development comparison. Inputs were previously exposed MIT-BIH, NSTDB, frozen gap/context descendants, and deterministic engineering signals. The study made no candidate lock, independent-validation claim, production change, diagnostic claim, or clinical-safety claim.

## A. Frozen integrity

The architecture start freeze is [architecture-cycle-start.json](start/architecture-cycle-start.json). Before outcome work it verified 69 Cycle-2 artifacts and 780 Phase-3 artifacts, and rehashed all 25,529 files in `backend/research/results/priority2r/cycle2/input-hashes.json` (SHA-256 `fa46f231f5ab3a59df63a59198e9b8b443bbc212b994566e602f9bd2a227cb12`). Final verification repeated that check with no mismatches. The protected manifest covers the previously frozen production, Priority #1 validity/qualified behavior, C01/C02, datasets, and related inputs.

Prior evidence remains unchanged: Phase 3 decision `LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT` (report SHA-256 `ebca93c4d98ad69a246ca69274910b33218af7b26a276d7495c435d74d1bfb0e`; inventory `dbcb97bd2e799c4ec96dc1887a1f2ed0ac8e5e3c0281188f15fd0ec298577aa5`); Cycle 2 classification `ROOT CAUSES IMPROVED, BUT NO DEFENSIBLE REMEDIATION CANDIDATE YET` (report SHA-256 `18299a22ff3c8006071f8355768bfd38c4864435bd4473ce723ce153a6f6d119`; inventory `23c1a514d3fda69f4402c57a7c689c2b2cfc89c20949f650ec4689c8303dbf06`). The frozen comparator is `backend/research/priority2/evaluation.py`, SHA-256 `dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49`.

C01/C02 source hashes and configuration hashes are sealed in the study protocol and start record. The Cycle-2 inventory contains no separately registered model artifact; the 25,529-file protected-input verification nevertheless covers the frozen source/config/data files. This cycle did not alter the current detector, filters, API, UI, persistence, quality models, validity provenance, or qualified-output behavior. No new annotated database was accessed.

## B. Architecture provenance

The benchmark used the locally installed WFDB 4.3.1 implementation, source `backend/.venv/Lib/site-packages/wfdb/processing/qrs.py`, SHA-256 `ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a`; the package is MIT licensed (license SHA-256 `12e06e4e62afe9a31864587484f78d511a7a3b5eb63de48b31f6997c0eeee474`). The release is pinned to [WFDB 4.3.1](https://github.com/MIT-LCP/wfdb-python/releases/tag/v4.3.1), with the [tagged XQRS/GQRS source](https://github.com/MIT-LCP/wfdb-python/blob/v4.3.1/wfdb/processing/qrs.py), [versioned processing documentation](https://wfdb.readthedocs.io/en/4.3.1/processing.html), and [PhysioNet GQRS documentation](https://physionet.org/physiotools/wag/gqrs-1.htm). Evaluation executed the installed file; the online source is provenance, not a substitute for the local hash.

| Architecture | Frozen implementation and input | Native behavior and output semantics |
|---|---|---|
| Frozen current | Existing project detector; source hash `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987`; frozen evaluator above. | Existing behavior retained as comparator; no C01/C02 or production change was introduced by this study. |
| WFDB XQRS 4.3.1 default | `wfdb.processing.XQRS`, Python, calibrated physical mV and native `fs`; MIT license. | Default config: `hr_init=75`, `hr_max=200`, `hr_min=25`, `qrs_width=0.1`, `qrs_thr_init=0.13`, `qrs_thr_min=0`, `ref_period=0.2`, `t_inspect_period=0`; `learn=True`, `verbose=False`. The installed implementation uses its 5–20 Hz order-2 Butterworth forward-backward filter, Ricker/Mexican-hat moving-wave integration, adaptive QRS/noise and RR state, refractory decisions, and RR-based backsearch. It returns a detector-native QRS fiducial, not a validated anatomical R landmark. A fresh instance was used per span. |
| WFDB GQRS 4.3.1 default | `wfdb.processing.gqrs_detect`, Python, calibrated physical mV through `sig=` and native `fs`; same WFDB license/source hash. | WFDB’s physical-input route internally derives a 24-bit digital representation; no MIT-BIH ADC header gain/zero was supplied. The `d_sig` route requires actual `adc_gain` and `adc_zero`, so generic uncalibrated digital counts remain ineligible. Default threshold/HR/RR/QS/QT/RT/QRS parameters are preserved in the source audit and protocol. Its filtering, matched-filter/convolution, adaptive interval and amplitude logic, refractory/T-wave/backsearch behavior are the installed implementation. It returns a GQRS annotation coordinate, treated only as a QRS fiducial. A new call/state was used per span. The local WFDB documentation notes this port is not actively supported and has known issues. |
| Architecture C | Pan–Tompkins/Hamilton family excluded before scoring. | No third exact, version-pinned, licensed reference implementation and publication relationship could be sealed; it was not replaced after outcomes. Eligibility: `NOT ELIGIBLE — IMPLEMENTATION PROVENANCE INSUFFICIENT`. |

The frozen protocol records all hashes, defaults, adapter contracts, and exclusions in [architecture-study-protocol.json](architecture-study-protocol.json), sealed before scoring. Parameters were not tuned. The unchanged comparator uses inclusive one-to-one matching within 150 ms.

## C. Native full-record development

All 48 previously exposed MIT-BIH records, both channels, native 360 Hz, and calibrated physical signals were used. No display-filter preprocessing or resampling was added to either native detector. Counts below are descriptive matched-channel aggregates, not a winner score. GQRS totals cover 95 returned channels; its remaining channel is unavailable and is not scored.

| Architecture/mode | Scored channels | TP | FP | FN | Sensitivity | PPV | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen current | 96/96 | 209,662 | 1,350 | 9,326 | 0.9574 | 0.9936 | 0.9752 |
| XQRS native QRS fiducial | 96/96 | 214,041 | 3,673 | 4,947 | 0.9774 | 0.9831 | 0.9803 |
| GQRS native QRS fiducial | 95/96 | 213,498 | 2,329 | 2,889 | 0.9866* | 0.9892* | 0.9879* |

`*` GQRS metrics apply only to returned channels and must be read with the unavailable record-200/channel-1 result described below. No zero-output channel occurred among scored full-record results. Runtime sums across full-record invocations were 22.25 s frozen current, 414.98 s XQRS, and 1,484.83 s GQRS including the timed-out invocation; these are research invocation sums, not end-to-end product latency.

Per-record distributions preserve the tradeoffs: median record sensitivity/PPV were 0.9877/0.9999 for current (48 complete), 0.9947/0.9986 for XQRS (48), and 0.9985/0.9975 for GQRS (47 complete). Minimum sensitivity was current record 208 (0.6636), XQRS record 200 (0.5734), and GQRS record 101 (0.5488). Minimum PPV was current record 101 (0.8413), XQRS record 101 (0.6889), and GQRS record 108 (0.9215). These minima and the full record/channel distributions are in [architecture-native-record-results.csv](architecture-native-record-results.csv); this report does not select an architecture by pooled F1.

The native timing table contains each matched event. Signed p50/p95 and absolute p50/p95 offsets in milliseconds were: current `0 / 55.556`, `2.778 / 58.333`; XQRS native `0 / 33.333`, `2.778 / 44.444`; XQRS localized `0 / 47.222`, `2.778 / 52.778`; GQRS native `−36.111 / 2.778`, `36.111 / 58.333`; and GQRS localized `0 / 41.667`, `2.778 / 47.222`. Timing sign follows the frozen evaluator. Complete event-level distributions, channel identity, and denominators are in [architecture-native-timing.csv](architecture-native-timing.csv).

Native symbol sensitivity is reported without assigning false positives to symbols:

| Symbol | Frozen current | XQRS native | GQRS native |
|---|---:|---:|---:|
| V | 12,629/14,260 (88.56%) | 12,677/14,260 (88.90%) | 13,316/13,434 scored (99.12%); 826 unavailable |
| `/` | 13,160/14,056 (93.63%) | 13,827/14,056 (98.37%) | 14,044/14,056 (99.91%) |
| f | 1,790/1,964 (91.14%) | 1,948/1,964 (99.19%) | 1,951/1,964 (99.34%) |
| a | 141/300 (47.00%) | 157/300 (52.33%) | 281/300 (93.67%) |

The GQRS V denominator omits references from the timed-out channel. Other symbols, both modes, and per-record strata are retained in [architecture-native-symbol-results.csv](architecture-native-symbol-results.csv). XQRS miss traces expose architecture-specific categories; GQRS’s wrapper exposes output coordinates but not internal rejection lineage.

## D. Frozen 8,920 threshold-miss recovery

Each row in [architecture-current-threshold-miss-recovery.csv](architecture-current-threshold-miss-recovery.csv) is one reference missed by the frozen current detector’s `below_threshold` stage. The same frozen comparator was applied; matches are development evidence and not proof of anatomical correctness.

| Architecture/mode | Recovered | Scored denominator | Unavailable |
|---|---:|---:|---:|
| XQRS native | 6,497 | 8,920 | 0 |
| XQRS localized | 6,483 | 8,920 | 0 |
| GQRS native | 7,147 | 8,127 | 793 |
| GQRS localized | 7,152 | 8,127 | 793 |

Among XQRS’s 2,423 native unmatched references, trace categories were adaptive-threshold rejection 2,345, QRS fiducial outside the frozen match/competing decisions 56, refractory rejection 20, and no MWI local peak within 150 ms 2. The GQRS wrapper attributes 980 unmatched scored references to no native fiducial within 150 ms but does not expose an internal cause; 793 more are unscored because the full-channel invocation timed out. Localized outcomes retain 24 XQRS and 27 GQRS extrema that moved outside the 150 ms comparator among otherwise relevant pairs.

## E. Record 104 / channel 0

The frozen baseline has 2,229 eligible references, TP 1,230, FP 2, FN 999; 998 misses are in the threshold-miss set (863 `/`, 133 `f`, one `Q`, one `V`).

| Architecture/mode | TP | FP | FN | Of 998 threshold misses recovered | FP change vs current |
|---|---:|---:|---:|---:|---:|
| Frozen current | 1,230 | 2 | 999 | 0 | 0 |
| XQRS native | 2,223 | 16 | 6 | 995 | +14 |
| XQRS localized | 2,224 | 15 | 5 | 995 | +13 |
| GQRS native | 2,224 | 21 | 5 | 997 | +19 |
| GQRS localized | 2,225 | 20 | 4 | 997 | +18 |

XQRS recovered 861/863 `/` and 132/133 `f` misses; GQRS recovered 862/863 `/` and 133/133 `f` misses. Exact timing, initialization, and symbol outcomes are retained in [architecture-record104-results.csv](architecture-record104-results.csv). The record was not used for tuning.

## F. Boundary, gap, context, and short-span behavior

On the fixed 200-reference immediate-boundary sentinel, XQRS native and localized each matched 98/200 (FN 102); GQRS native matched 76/200 (FN 124), and localized remained 76/200. Across the repeated case windows (339,425.64 observed seconds, about 94.3 hours), unmatched detector outputs corresponded to 46.75/hour for XQRS native, 46.60/hour localized, and 50.19/hour for GQRS. This is a detector-level denominator over repeated development descendants, not an independent-subject rate. The previously frozen current detector matched 0/200 on this sentinel; its uninterrupted control matched 190/200.

| Architecture/mode | TP/FN | FP across the fixed case windows | False detections per observed hour |
|---|---:|---:|---:|
| XQRS native | 98 / 102 | 4,408 | 46.75 |
| XQRS localized | 98 / 102 | 4,394 | 46.60 |
| GQRS native | 76 / 124 | 4,732 | 50.19 |
| GQRS localized | 76 / 124 | 4,732 | 50.19 |

XQRS’s 102 boundary misses were traced as 81 refractory rejections, 18 adaptive-threshold rejections, and 3 other fiducial/competition behavior. GQRS had 124 native misses with no internal rejection lineage exposed by the wrapper; localization left the net TP count unchanged and moved one previously matched event outside the frozen window while recovering one other event.

All 592 frozen gap descendants were run with fresh state for each contiguous observed span, with no concatenation, opposite-gap waveform/state/RR access, or cross-gap borrowing. The paired gap output has 2,960 rows (current once, each alternate in native and localized modes). Totals below aggregate repeated descendants and must not be read as independent people:

| Architecture/mode | TP | FP | FN | Observed but unprocessable references |
|---|---:|---:|---:|---:|
| Frozen current | 1,433,990 | 4,399 | 54,832 | 64 |
| XQRS native | 1,474,567 | 13,620 | 14,239 | 80 |
| XQRS localized | 1,474,605 | 13,582 | 14,185 | 80 |
| GQRS native | 1,483,458 | 15,483 | 5,428 | 0 |
| GQRS localized | 1,483,555 | 15,386 | 5,267 | 0 |

XQRS span statuses: 1,200 success, 80 insufficient numerical context, 16 successful zero detections. GQRS: 1,184 success and 112 successful zero detections; no gap timeout occurred. The per-case lost/gained fields compare only each architecture with its own uninterrupted result. The gap manifest contains records 100, 106, 114, 122, 203, 213, 222, and 234; it has no record-200 descendants. Thus the record-200 GQRS timeout does not affect these paired rows. [architecture-runner-correction-04.json](architecture-runner-correction-04.json) documents the canonical-status guard and this audit.

The same-side context surface contains 330 fixed strata × 36 ordered context pairs, with both alternate modes (47,520 output rows). Native target matches for the symmetric diagonal show why no universal context cutoff is justified:

| Pre/post samples each | XQRS native /330 | GQRS native /330 |
|---:|---:|---:|
| 28 | 0 | 0 |
| 90 | 311 | 0 |
| 180 | 314 | 41 |
| 360 | 318 | 215 |
| 720 | 319 | 302 |
| 2,880 | 312 | 311 |

Localized outputs, all 36 pre/post combinations, and structured statuses are in [architecture-context-results.csv](architecture-context-results.csv). Inference received no labels and accessed no opposite-side samples. The [context figure](figures/07_same_side_context_response.png) retains the full response surface.

Short-span rows distinguish processability, initialization, output, and match behavior. Among 112 selected alternate-detector spans per architecture, XQRS returned 16 success, 16 successful zero-detection, and 80 insufficient-numerical-context statuses; GQRS returned 112 successful zero-detection statuses. The frozen current path had 48 processable and 64 insufficient-filter-context rows. These observations do not define a production minimum span. See [architecture-short-span-results.csv](architecture-short-span-results.csv).

## G. NSTDB exposed-development robustness

There are two parent records only (118 and 119), both channels, six frozen SNRs, and 336 interval rows per architecture/mode. This is not population generalization and SNR is not a clinical quality label. The table gives native-mode FN/FP by SNR; localized-mode results remain separate in the complete [NSTDB table](architecture-nstdb-results.csv) and [figure](figures/09_nstdb_by_snr.png).

| SNR | Frozen FN/FP | XQRS FN/FP | GQRS FN/FP |
|---:|---:|---:|---:|
| −6 dB | 1,931 / 2,071 | 1,092 / 3,344 | 806 / 4,400 |
| 0 dB | 857 / 1,554 | 286 / 2,273 | 576 / 3,745 |
| +6 dB | 114 / 640 | 85 / 874 | 249 / 2,646 |
| +12 dB | 7 / 79 | 12 / 127 | 50 / 1,332 |
| +18 dB | 3 / 0 | 1 / 4 | 9 / 481 |
| +24 dB | 3 / 0 | 1 / 4 | 6 / 81 |

The GQRS false-detection burden remains high across this exposed protocol, including cleaner SNRs. The dataset contains only the two frozen parent records and their prescribed clean/noisy intervals.

## H. Localization integration

Native QRS detection and downstream point localization were measured separately. The one frozen adapter applies the current project’s local absolute display-filtered extremum within ±`round(0.10*fs)`, relative to a median baseline in the same-span ±`round(0.30*fs)` interval. It uses no labels, polarity, threshold, endpoint, or competition logic. Outputs are called localized beat extrema, not validated R landmarks.

Across complete full-record channels, localization lost/gained matches were XQRS 85/80 (net −5 across 96 channels) and GQRS 62/92 (net +30 across 95 scored channels); the timed-out GQRS channel is unavailable. Record 104 shows the small recovery/FP changes in Section E. Localization may provide a sample for downstream amplitude lookup, but this study does not establish that it is an anatomically appropriate R sample or validate morphology/segment behavior. Native and localized per-channel metrics and offsets are in [architecture-localization-results.csv](architecture-localization-results.csv) and [figure 10](figures/10_native_vs_localized_timing.png).

## I. Engineering and numerical compatibility

Each alternate architecture has 33 deterministic engineering cases spanning 250, 360, and 500 Hz, including flat/pathological amplitudes and short inputs. Successful outputs were deterministic and inside the input sample grid. XQRS returned 7 success, 23 successful-zero, and 3 structured exceptions (empty input, one at each rate). GQRS returned 3 success, 24 successful-zero, and 6 structured exceptions: three empty-input `ValueError`s and three high-finite-amplitude `OverflowError`s, one of each category per rate. These are engineering outcomes, not non-360-Hz clinical validation. Exact inputs, units, status, output coordinates, and exceptions are in [architecture-engineering-results.csv](architecture-engineering-results.csv).

## J. Candidate eligibility

No C03/C04/C05 candidate is registered. XQRS is a reproducible default architecture with a physical-unit input contract and extensive internal traceability, and it recovers many of the frozen threshold misses. It also increases false detections, leaves poor record-101 PPV and record-200 sensitivity, only matches 98/200 boundary references, and has context-dependent early-span behavior. The frozen localization adapter does not remedy all integration tradeoffs.

GQRS remains a research comparator. Its WFDB physical-mV route is reproducible without MIT-BIH header calibration, while the direct digital-input route needs real gain/zero metadata. GQRS recovers many scored references but has substantial NSTDB/gap false detections, only 76/200 boundary matches, engineering overflow exceptions, and one full-record timeout. Its wrapper also does not expose internal failure lineage. Neither architecture provides the complete product-compatible boundary, localization, and failure-handling case required for a second candidate-lock gate. C01/C02 were not bolted onto either architecture; their specific internal mechanisms are not applicable to these faithful detectors.

## K. Risks and unresolved behavior

The GQRS full-record invocation for MIT-BIH record 200/channel 1 exceeded the fixed research execution budget and is recorded as `execution_timeout` (reported runtime 886.14 s). The corrected full output has no TP/FP/FN, sensitivity, PPV, F1, or zero-detection claim for that channel; all 2,601 observed references are unavailable. In the frozen 8,920-miss subset, 793 of those references are unavailable and excluded from the GQRS recovery denominator. A previous cached empty result was not treated as evidence. The runner now makes the canonical full-stage status authoritative, with a regression test. No gap descendant comes from record 200, so no gap comparison row is affected.

GQRS internal failure causes remain uninterpretable where the wrapper provides no decision trace. The context grid is non-monotonic and does not support a universal context requirement. All annotated evidence is previously exposed development, and both MIT-BIH and NSTDB reuse is not independent validation. No result supports diagnostic accuracy, clinical safety, or universal generalization.

## L. Tests and verification

Final checks passed: full backend **457/457**; frozen evaluator **38/38**; previous Priority #2R regression group **83/83**; Cycle-2 **17/17**; architecture-cycle adapters **16/16**; Ruff `check .`; `git diff --check`; and architecture module `compileall`. Five non-failing warnings were emitted during the full backend suite (Starlette/httpx deprecation, two NumPy non-finite-statistic runtime warnings, and one pandas mixed-type warning). The protected-input and prior-artifact rehash had zero mismatches. Detailed machine-readable counts and hashes are in [architecture-verification.json](architecture-verification.json).

## M. Protected systems

The start freeze was taken in an already-dirty worktree because earlier authorized Priority #1/Priority #2 work existed. This architecture cycle changed only research runner/test code and research documentation/figures. Current production detector, filter, evaluator, Priority #1 validity/qualified sources, C01/C02, frontend, and frozen data/config files match the protected start/input hashes. No quality model was changed. Validation quarantine remained active; no new annotated data, Phase 4, candidate-lock gate, production rollout, or Priority #3 work occurred.

## N. Final classification

**ARCHITECTURE STUDY COMPLETE — NO DEFENSIBLE CANDIDATE**

## Figure gallery

1. [Full-record paired sensitivity and PPV](figures/01_full_record_paired_se_ppv.png)
2. [Timing-offset distributions](figures/02_timing_offset_distributions.png)
3. [Frozen threshold-miss recovery](figures/03_frozen_threshold_miss_recovery.png)
4. [Record 104 / channel 0](figures/04_record104_channel0.png)
5. [Reference-symbol sensitivity](figures/05_reference_symbol_sensitivity.png)
6. [Boundary true positives and false detections](figures/06_boundary_tp_and_fp_rate.png)
7. [Same-side context response](figures/07_same_side_context_response.png)
8. [Gap lost/gained matches](figures/08_gap_lost_and_gained_matches.png)
9. [NSTDB results by SNR](figures/09_nstdb_by_snr.png)
10. [Native versus localized timing](figures/10_native_vs_localized_timing.png)
