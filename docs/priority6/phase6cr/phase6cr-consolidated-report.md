# Priority 6C-R — consolidated research report

This report combines the eight Phase 6C-R reports; the prospective freeze and aggregate results remain separate machine-readable artifacts.

## Contents

- [Executive handoff](#executive-handoff)
- [Baseline and objectives](#baseline-and-objectives)
- [QRS refinement](#qrs-refinement)
- [P/T refinement](#pt-refinement)
- [Beat-association investigation](#beat-association)
- [Development protocol](#development-protocol)
- [Development comparison](#development-comparison)
- [Verification](#verification)


## Executive handoff

**PHASE_6CR_COMPLETE_WITH_LIMITATIONS**

**Independent scientific evaluation: BLOCKED**

Research-only source-grid QRS and P/T peak relocation candidates, a missed-R uncertainty diagnostic, synthetic safety tests and a pre-frozen 12-record × three-lead exploratory comparison are complete. The selected production `dwt_cwt_onset` method, production detector, validity, formulas, frontend, assistant and prior evidence remain unchanged. No independent or clinical measurement qualification is claimed.

| Candidate | Decision | Evidence and limitation |
|---|---|---|
| QRS slope-envelope v1 | **REVISE** | In 330 structurally eligible development references, offset median/p95 improved 10/54 to 8/32 ms at 321/330 coverage; onset median worsened 10 to 16 ms and lead-I onset p95 30 to 56.6 ms. The candidate requires strict real-input handling and full-beat ordering checks before integration. |
| QRS real-input wrapper v2 | **REVISE** | Separate synthetic-only revision rejects complex and other unsupported inputs. It preserves v1's localization and full-beat ordering limitations and has not received a development comparison. |
| P/T detrended extremum v1 | **REVISE** | Relocated 265 P and 261 T peaks in the development run, with reduced availability. P/T accuracy is not evaluable; a synthetic close competing-peak counterexample was discovered after the freeze. |
| P/T close-competition v2 | **RETAIN_FOR_FURTHER_RESEARCH** | Separate synthetic revision addresses the discovered counterexample without rewriting v1. It has not been run on development records and may retain a baseline for valid ripple; no accuracy or coverage claim is supported. |
| Intervening-slope diagnostic v1 | **REVISE** | Detects the constructed steep missed-R scenario and an extra detected R, but valid steep T waves may flag and low-slope missed beats may escape. It produces uncertainty, not a beat or diagnosis. |

See [comparison](#development-comparison) for denominators, paired results and lead-specific regressions, [P/T](#pt-refinement) for the v1 counterexample and v2 revision, and [verification](#verification) for test counts, identities and environment limitations. LUDB remains `DEVELOPMENT_OR_DESCRIPTIVE_ONLY`; its reserved partition was not accessed. P/T-to-QRS same-beat references, subject independence, dataset exposure, independent custody and prospectively approved clinical/statistical criteria remain unresolved.

Next, extend the separately versioned QRS wrapper with full-beat safety contracts, isolate evaluator failures and preserve detailed guard reasons. Prospectively freeze a new development-only comparison of P/T v2 and revised QRS on allowlisted records, including clinician-adjudicated wave identity and the close-peak/missed-R counterexamples. Before any sealed accuracy evaluation, establish an independently eligible reference cohort with subject linkage and rights verified, separate authenticated custodian and denied developer access, qualified annotation semantics, and independent clinical/statistical approval of prospective acceptance criteria. No promotion, reserved-LUDB scoring, clinical interpretation or QTc is authorized by this handoff.


## Baseline and objectives

The `codex/priority6-phase6cr` branch starts at latest Phase 6C HEAD `09aeb76f8445cb5a84121667bc4941442dcb7f31`; the Phase 6C research commit was `ce4a00eed7eac4393509c3a0ffe95aa80a694a9f`, itself based on integrated Phase 6B `de5254b50f0064c4a838e8eb09b8a3fd0e1d78da`. The starting worktree was clean. The original separate workspace retains its modified viewer and untracked Phase 6B copies. Existing reports in Phase 6A, 6B, 6B-R, finalization and 6C, and Priority 4/4R frozen evidence are historical artifacts, not revised results.

The application selects `dwt_cwt_onset`, NeuroKit2 DWT with guarded CWT onset, qualified preprocessing and existing R detector. Production source hashes at the baseline: delineation `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f`; peaks `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987`; validity `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db`; qualified processing `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc`; lock `c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da`. Exact working-file and dependency identities are in the [prospective freeze](development-freeze-v1.json).

The frozen 77-record QTDB evaluation reported comparator PR/QRS/QT/P-duration coverage 79.73/86.52/80.92/81.65% and p95 absolute errors 132/124/212/104 ms respectively. Previously exposed QTDB is not an untouched test cohort. Phase 4R documented a missed R with a 2,608 ms QT estimate versus 528 ms reference for the rejected prominence candidate; it did not establish the same mechanism in the selected hybrid. Earlier DWT onset bias and individual incorrect QRS boundaries are confirmed research observations; their precise physiological causes remain hypotheses.

Phase 6C used eight 10-second LUDB lead-I development records. Its QRS disagreement guard reduced QRS-onset coverage from 71/72 to 57/72 and did not move boundaries; its midpoint guard rejected some conflicts but missed a synthetic wrong-cycle case. P/T accuracy was not evaluable without expert-supported wave-to-beat identity. The objective here is to test actual source-grid QRS and P/T relocation, and a separate uncertainty diagnostic, without changing production or pretending that localization or physiology is validated. The protocol fixes selection of 12 development records × three leads before the v1 comparison; LUDB remains exposed upstream and descriptive-only.

The installed NeuroKit2 0.3.0 T scoring subtracts a signed latency deviation, unlike P's absolute deviation. A controlled synthetic probe changes only that expression for the same amplitude/time candidates; it illustrates different ranking, not a demonstrated bug or benefit. No third-party package is modified. Its [upstream discussion](https://github.com/neuropsychology/NeuroKit/pull/1220) identifies the question, not an independent validation for this project.


## QRS refinement

The independent research function `refine_qrs` proposes a new pair of QRS boundaries from the absolute derivative of the existing qualified filtered waveform. It uses an 8-ms moving envelope in a search extending 40 ms beyond each baseline boundary. The activity threshold is the larger of 12% of peak slope or three times the median edge slope; excessive edge noise or insufficient evidence causes baseline fallback. It accepts a proposed pair only when both endpoints stay within their search margins and qualified half-open span, strictly surround the original detected R, have continuous finite observed support, and cross no other qualified R. Original and proposed indices plus decision reasons are held in transient audit; the algorithm neither filters again nor adds peaks. This is an explainable exploratory hypothesis, not a calibrated detector or clinical tolerance.

The candidate produces only QRS comparison quantities: it does not repair P/Q/S/T landmarks or compute PR/QT. It does not validate proposed QRS boundaries against P offset, Q/S peaks or T onset. Combining its result into a complete beat would require revalidating all landmark ordering and recomputing or withholding dependent measurements and summaries. It cannot establish whether a boundary corresponds to the true expert boundary merely from local energy; it can be affected by nearby P/T activity, broad complexes, noise, morphology, filtering and rate-dependent discretization. An independent code review identified a standalone-input limitation: complex arrays are not explicitly rejected by the v1 QRS function before conversion to real values. Actual LUDB physical inputs and qualified filtered signals in this comparison were real-valued. A future revision must explicitly reject complex inputs; the frozen v1 code and results are retained unchanged.

The 24 synthetic cases exercise original-grid relocation on triangles at 250/360/500 Hz, narrow and wide QRS, inverted and biphasic shapes, flat and noisy signals, edge support, excluded and nonfinite samples, and nearby R conflicts. These tests establish defined software behavior for constructed cases, not ECG landmark accuracy. Actual multi-lead onset, offset and duration errors, common-case regression counts and shifts are reported in [development comparison](#development-comparison) and the aggregate JSON. Failed or unclear cases are included in denominators as prescribed; fallback is not a relocation.

After the v1 freeze, a separately versioned `qrs_v2.py` wrapper was added. It explicitly rejects complex (even zero-imaginary), boolean, string and non-vector inputs before delegating real numeric inputs unchanged to v1. Eight synthetic tests cover rejection and unchanged valid-input behavior. V2 was not used in the v1 development run, and it does not fix the observed localization regressions or full-beat ordering limitation. It remains research-only and requires a separately frozen real-data evaluation.


## P/T refinement

`pt_detrended_extremum_v1` first applies the existing conservative Phase 6C observed-span and detected-R midpoint guard. For a complete P or T onset/peak/offset triple, it detrends the qualified filtered waveform by the line joining its existing boundaries and finds local extrema in absolute residual amplitude, so positive and negative waves can propose a source-grid peak. A single sufficiently prominent local extremum may relocate the peak; nearly equal competing extrema, flat or low-signal cases retain the guarded baseline. Boundaries are not relocated, missing waves are not invented, and peak time is `sample / fs`. At a newly proposed peak, stale amplitudes are removed except the known qualified filtered value. Existing intervals retain unchanged endpoints, and region summaries are withheld rather than kept stale. The audit preserves original/proposed positions and reason in memory.

These operations cannot verify P/T wave identity. The midpoint guard can reject legitimate unusual morphology and can still accept a wrong-cycle wave after a missed R. Equal biphasic extremes sufficiently far apart fall back; a dominant biphasic component need not be the clinically appropriate peak. A reviewer found a counterexample: `find_peaks` enforces 40-ms spacing *before* the competing-extrema check. On a 500-Hz synthetic signal containing equal spikes at indices 49 and 53 inside [0,100], it returns index 53 as `single_dominant_extremum`. We reproduced this after the freeze; close competing peaks can therefore be falsely treated as unambiguous. The frozen v1 candidate requires revision, and its observed relocations must not be presented as validated. The candidate is not a reconstructed NeuroKit detector, and the 85% competing-peak ratio and 3× difference-noise rule are exploratory, not clinical thresholds. Fifteen synthetic tests cover positive, negative, low-amplitude and competing/biphasic examples, 250/360/500 Hz, missing or flat waves, nonfinite and excluded support, and cross-lead/ownership guards. They are software evidence only and did not catch the newly discovered close-peak case.

`compare_latency_rankings` is a controlled numerical probe, separate from this refiner. With equal candidate amplitudes at 0.15 and 0.25 seconds and expected latency 0.25 seconds, the signed T-style expression ranks the earlier candidate, while an absolute-deviation expression ranks the expected candidate. Everything else in that probe is held fixed. This demonstrates a mathematical difference, not the validity of either expression on ECGs; no installed NeuroKit code was modified and no real-data latency-sign comparison was conducted.

The development evaluator records prediction availability, accepted peak shifts, and coarse decision reasons; it does not export waveform samples or infer nearest P/T reference pairs. Because P/T-to-QRS wave identity is not independently qualified, P/T peak and boundary accuracy, PR, QT and P-duration reference errors are **NOT_EVALUABLE**. See [development comparison](#development-comparison). The v1 evaluator counts `guarded_wave_unavailable` but does not export the detailed underlying Phase 6C guard audit reasons; this limits interpretation of missingness.

### Separately versioned synthetic correction

After the v1 freeze, `pt_detrended_extremum_close_competition_v2` was added in `pt_v2.py` without changing v1. It checks all local extrema before the v1 minimum-distance suppression can hide a strong nearby competitor, retaining the guarded baseline and recording `close_competing_extrema` when the 85% competition condition is met. Seven additional synthetic tests include the 49/53-sample counterexample and demonstrate the changed decision. V2 can also retain a baseline for harmless ripple; a competitor below the exploratory 85% ratio can still escape. It has **not** been run on development records or compared with references; its physiological accuracy and coverage change are **NOT_EVALUABLE**. It is retained only for a separately frozen future research comparison.


## Beat-association investigation

`intervening_slope_diagnostic_v1` examines original-grid, observed, finite signal between the qualified QRS offset and the baseline T offset. It uses the anchored QRS maximum absolute sample-to-sample slope as a reference and flags activity at least 55% as steep after a 12-ms edge exclusion, or an already detected R inside that interval. The rule is a prespecified uncalibrated engineering hypothesis, not an R detector or physiological probability. It neither inserts an R peak nor changes the input output or candidate measurements. An unavailable endpoint, unsupported span or invalid input remains explicitly unavailable. A flag means uncertain activity, not a confirmed missed beat.

The synthetic Phase 6C wrong-cycle context plus a constructed steep intervening event is flagged. An already detected extra R is separately flagged. A steep but valid T waveform also triggers this rule, illustrating potential false uncertainty; a low-slope intervening beat can evade it. Thus neither sensitivity nor specificity is established. Phase 6C midpoint ownership continues to reject some reused and cross-cycle candidates, but its missing-R counterexample still exists. P/T relocation uses the existing midpoint guard and remains susceptible to its undetected-R failure; the separate diagnostic is deliberately not fused into its output.

The new synthetic tests cover extra R, absent anchors, invalid and excluded samples, span boundaries, incomplete contexts, false flags and missed low-slope activity. Tests of Phase 6C guard behavior cover candidate reuse and incomplete neighboring context. Development counts of flagged and unavailable contexts are in [comparison](#development-comparison); they do not establish which flags were physiologically correct or measure false-valid associations. The diagnostic retains activity sample and relative slope only transiently in memory, not as exported patient-level results. `REVISE` for research: an adjudicated development reference is required before choosing operational use or an abstention policy.


## Development protocol

This is an exploratory development comparison, not a held-out or clinical study. Before opening its results, freeze the code, this protocol, processing configuration, Python/dependency identities, NeuroKit source, exact development record IDs, official checksum manifest and development allowlist in `development-freeze-v1.json`. Refuse to process any waveform if the freeze differs. `--create-freeze` reads only manifests and code; it does not read recordings. Never overwrite a freeze or result. Revision after viewing results requires a new version and preserved prior output.

### Inputs and identity

From the unchanged LUDB 1.0.1 development manifest select the first 12 distinct listed record IDs, in manifest order; each selected record uses leads I, II and V1 in that order. Each record contributes all three leads, preserving record grouping; this is not a subject-disjoint test. The selection is independent of observed results. All 36 record-lead inputs must pass the existing development allowlist and each header, waveform and relevant lead annotation must match the official checksum manifest before reading. Missing or failed record-leads are counted, not silently dropped; their unknown reference denominators are explicitly a limitation. Native signal grid is 5,000 samples at 500 Hz, 10 seconds; use the existing qualified processing and Pan–Tompkins-inspired detector, default `ProcessingConfig`, with source provenance and observed-only support. No resampling, reserved LUDB records, external cohort, score-based selection, paid AI calls, or acquisition is authorized. The allowlist is cooperative, not independent custody.

The baseline is the API-selected `dwt_cwt_onset` with the exact source and NeuroKit 0.3.0 identified in the freeze. The QRS slope-envelope candidate (v1) proposes original-grid onset and offset jointly from an 8-ms moving absolute-slope envelope, ±40-ms baseline search extension and threshold max(12% peak, three times median edge slope), retaining baseline if unclear. Parameters are exploratory engineering hypotheses, not clinical limits. The P/T candidate (v1) applies Phase 6C midpoint/source guard and, within an already complete wave's existing boundaries, may choose a single dominant extremum of the linearly detrended, polarity-independent absolute waveform. Close competing extrema or low signal-to-noise retain the guarded baseline. No wave is invented. The association diagnostic separately flags intervening slope ≥55% of the anchored QRS maximum (12-ms edge exclusion), or an already detected intervening R; it does not insert a beat or automatically censor a result. These candidates are evaluated separately, not combined.

### Eligibility and analysis

Only structurally parsed same-record, same-lead QRS onset/marker/offset groups with full source-observed support are eligible. The generic LUDB QRS marker is not a verified anatomical R. Match an eligible annotated QRS to an existing detected R by the Phase 6B degree-one, one-to-one rule: the detected R lies inside inclusive onset/offset and neither has another eligible edge. Keep unmatched eligible reference groups in every outcome denominator. Ambiguous matches remain unmatched. On processing failure after annotation parsing, keep eligible references as unavailable; if annotation parsing itself fails its denominator cannot be established and the failure is reported separately. Candidate failure must never erase baseline values. Original QRS duration availability is required before deriving candidate duration; missing endpoints remain missing.

For onset, offset and QRS duration report eligible count, matched count, available count and coverage, absolute median, absolute linear-interpolated p95 and mean signed error, baseline-only/candidate-only availability and common-subset errors. Report counts of common cases better/worse, plus accepted shift signs and sizes. Summarize separately by lead. Results are descriptive, event-weighted and clustered by record and lead; do not infer independent observations, clinical significance or confidence intervals from this bounded exposed sample. Preserve unfavorable results and tails.

P/T reference wave-to-beat identity is unverified. Do not create nearest-wave pairings or numerical P/T, PR, QT or P-duration reference errors. Report available prediction counts, relocation and fallback/unavailability reasons and shifts by lead; a relocation is not an accuracy improvement. Retain original/proposed indices and decisions only in transient in-memory audit, never export raw waveforms, individual annotation positions or per-patient data. The same qualified span and channel, observed mask, detected R anchor, source indices and ordering are required throughout. Do not use candidate measurements to change production summaries.

### Timing, disclosure and reproducibility

Record preprocessing, baseline, QRS, P/T and association timing separately, total wall time, Python `tracemalloc` peak (not process RSS), Python version, OS and processor. The isolated worktree lacks the previously identified ignored research quality models; their presence/absence is part of the run environment, not a silent model promotion. Quality warnings and exceptions must be reported. No post-result tuning is permitted under v1. Exact-byte hashes require a Windows checkout with `git -c core.autocrlf=false`, as established in Phase 6C. Freeze source files include evaluator tests; `AI_PROVIDER=none` is used throughout. Independent evaluation remains blocked by upstream LUDB exposure, reference semantics, subject linkage, independent custody and unapproved prospective acceptance requirements.


## Development comparison

This fixed analysis used the first 12 manifest-ordered allowlisted LUDB 1.0.1 development records, leads I, II and V1 (36 record-leads), 10 seconds each at 500 Hz. The [freeze](development-freeze-v1.json) was created before the run. All 36 inputs were processed, with **390 detected beats**, **330 structurally eligible QRS groups**, **327 matched**, three unmatched references, 63 unmatched detected beats, no ambiguous reference matches, no rejected parser groups and no source or processing failures recorded. QRS references are lead-specific structural interpretations, not independently expert-qualified for this pipeline. These recordings and subjects are exposed development data; the three leads of each record are correlated.

### QRS: all eligible reference groups

Errors are in milliseconds; p95 uses linear interpolation. Baseline and candidate columns are each method's available cases. Common-case values differ only for onset because one baseline onset was available without both endpoints needed by the candidate. The candidate did not gain an available case.

| Endpoint | Baseline coverage | Candidate coverage | Baseline median / p95 / signed mean | Candidate median / p95 / signed mean | Common worse / better |
|---|---:|---:|---:|---:|---:|
| Onset | 322/330 (97.58%) | 321/330 (97.27%) | 10 / 45.9 / +2.27 | 16 / 42 / +9.79 | 182 / 97 of 321 |
| Offset | 321/330 (97.27%) | 321/330 (97.27%) | 10 / 54 / −11.34 | 8 / 32 / −9.43 | 98 / 166 of 321 |
| QRS duration | 321/330 (97.27%) | 321/330 (97.27%) | 22 / 58 / −13.62 | 24 / 52 / −19.23 | 147 / 135 of 321 |

For onset on the common 321 cases the baseline median/p95/signed mean was 10/46/+2.28 ms versus 16/42/+9.79 ms for the candidate. The candidate is not uniformly better: lead I onset p95 worsened from 30 to 56.6 ms and duration median from 12 to 24 ms. Lead II onset median worsened from 8 to 18 ms on the common cases. Lead V1 offset median/p95 improved from 16/54 to 6/22 ms and duration median from 38 to 26 ms, while V1 onset still worsened on 53 of 107 common cases. These observations are descriptive and conditional, not statistical or clinical conclusions. Complete by-lead and own/common metrics are in [aggregate results](development-results-v1.json).

Across all 390 detected beats, 345 had both baseline QRS boundaries available for candidate processing. Of these, 313 pairs were accepted by the slope criterion; 32 fell back (30 search-limit, one ambiguous slope/noise, one order/span conflict). Forty-five lacked a required baseline endpoint and were unavailable as a QRS candidate. Onset shifts among 345 candidate pairs were negative/zero/positive **87/32/226**, median **+10 ms**, maximum absolute **40 ms**. Offset shifts were **115/52/178**, median **+2 ms**, maximum absolute **40 ms**. A shift is not itself an improvement; 40 ms is the predeclared search limit, not an error tolerance.

### P/T and association

Among all 390 detected beats, baseline P-peak availability was **336**, guarded candidate availability **311**; T-peak availability was **329** versus **299**. V1 relocated **265 P peaks** and **261 T peaks**, with median signed shifts **+2 ms** and **+4 ms**, maximum absolute shifts **44 ms** and **46 ms** respectively. It left 46 P and 34 T peaks unchanged; four T waves retained their guarded baseline due to competing extrema; 79 P and 91 T outputs were unavailable after guarding. These counts are decisions, not adjudicated correctness or reference coverage. Lead-specific available counts and shift distributions are in the JSON. P/T peak/boundary, PR, QT and P-duration errors remain **NOT_EVALUABLE** because wave identity and same-beat reference are unverified. A separately versioned v2 fixes the synthetic close-peak counterexample but was not included in this frozen development run.

The separate association diagnostic marked **13** contexts suspicious for relatively high slope, **316** without such activity, and **61** unavailable due to missing or invalid indices. These are 390 engineering decisions, not confirmed missed beats or false-valid rates. Synthetic tests show both detected and missed examples and potential false flags.

### Failure accounting and limitations

No source or outer processing exception was recorded in this run. A review found the v1 evaluator's broad outer exception could mask a successful baseline if a later diagnostic or aggregation exception occurred; although the recorded zero failures avoid that specific issue here, a later evaluator must isolate failures. The aggregate P/T output does not distinguish every underlying guard rejection reason. The quality subsystem logged nonfatal missing optional research-model warnings in this isolated checkout. No model was promoted. Outcomes do not establish generalization to other sampling rates, independent subjects, an independently sealed cohort, or clinical use.


## Verification

Starting HEAD was `09aeb76f8445cb5a84121667bc4941442dcb7f31` on clean `codex/priority6-phase6c` in the integration worktree; the new branch is `codex/priority6-phase6cr`. The original workspace remains on `codex/priority6-phase6br`, with its user-owned viewer modification and pre-existing untracked Phase 6B copies. Its viewer SHA-256 remains `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9`. Tests ran with `AI_PROVIDER=none`, existing Python 3.13.14 virtual environment and pytest cache disabled; none establishes clinical accuracy.

| Verification | Result |
|---|---|
| New frozen-v1 QRS, P/T, association and evaluator synthetic tests | **56 passed**, two dependency deprecation warnings. |
| Separate post-freeze P/T v2 synthetic tests | **7 passed**, two dependency deprecation warnings. This revision was not used in the v1 data run. |
| Separate post-freeze QRS v2 input-validation synthetic tests | **8 passed**, two dependency deprecation warnings. This revision was not used in the v1 data run. |
| Existing Phase 6C guards/evaluator, Phase 6B parser, Phase 6B-R association, measurement validity and delineation tests | **137 passed**, four warnings: two dependency deprecations and two NumPy warnings in nonfinite-signal cases. |
| Selected Priority 2R R-detector protection/gate tests | **13 passed, 13 deselected**, two dependency warnings. The protected-source/model guard also passed unchanged in the original workspace (**1 passed**, two warnings). |
| Research lint and lock | Ruff passed for all current Phase 6C-R modules and tests; `uv lock --check --offline` passed (74 packages; check used installed Python 3.14.4, while tests used the existing 3.13.14 environment). No dependency change was made. |
| Frozen v1 identities | Before loading any recording and again after the run, source files, protocol, selected development IDs, processing settings, manifests, versions and NeuroKit source matched [development-freeze-v1.json](development-freeze-v1.json), SHA-256 `335188e29b9af824954e08cf70fc7c5f512f9cf05f230c4b67b8e0e52967a5ec`. Aggregate result SHA-256 `c23e46dc5f6bfdf32a8ad288b2ea7510765f2b6fdd9e228233b83723071c3815`. V2 P/T source SHA-256 `91544aba1c3472c5fa6c6070b3cacbc2da4f0925ecf9185cd42ed7f951efc959` and synthetic test `ef6d53eefb926cc15974190f95afac3030b2e850d80268bd3fcd6a4776daaeed`; they were added after v1 and not included in its freeze. |
| Protected source and earlier evidence | Git diff against the starting HEAD has no changes to tracked files; production source, frontend, prior reports/results and frozen Priority 4/4R artifacts are unchanged. Source SHA-256 values are recorded in [baseline](#baseline-and-objectives). |
| Dataset boundary | Only the exact 12 manifest-ordered development records and I, II, V1 were loaded through the existing development allowlist, after official checksum validation. No provisional reserved waveform or annotation was accessed by this workflow. The cooperative access log may be appended and is not an independent security audit. No dataset was downloaded, re-extracted or repartitioned. |

The previous Phase 6C isolated-checkout campaign documented four historical-resource failures because ignored NSTDB/manifest inputs were absent, and those tests passed unchanged in the original workspace. We did not rerun those four here or weaken their assertions. The optional `butqdb-sqi-v2-research` and `challenge2017-noise-sqi-v1` model files remain absent in this isolated checkout; the quality subsystem logged repeated warnings and fell back. No processing exception was recorded. This environment condition limits exact reproducibility; no model was copied or promoted.

The 36-record-lead exploratory run took **221.15 s** wall time: preprocessing **152.07 s**, baseline **39.84 s**, QRS refinement **0.81 s**, P/T refinement **3.59 s**, and association diagnostic **0.63 s**. Other work and instrumentation contribute to wall time. Python `tracemalloc` peak was **65,168,019 bytes**; this is Python-traced allocation, not native process memory. A live Windows process snapshot during the run reported peak working set **261,836,800 bytes**; it is only a lower bound on the run's final process peak, not a measured final peak or production capacity benchmark. Platform was Windows 11 build 26200, AMD64 Family 23 Model 24 Stepping 1; 500 Hz, 10 seconds per record-lead. Tests overlapped part of the run, and timings are not a controlled performance benchmark.

Independent review found the v1 QRS complex-input validation and full-beat ordering gaps, P/T close-peak ambiguity, coarse P/T guard-reason accounting, and broad per-record exception scope. The v1 dataset run has zero recorded outer processing failures, but these remain limitations; see the candidate and comparison reports. The user-requested no-reserved-data boundary is implemented through the allowlist and code review, not claimed as tamper-proof custody. P/T v2 corrects only the demonstrated synthetic close-peak case and does not fix reference identity.

The post-freeze QRS v2 wrapper SHA-256 is `8425a0c417b5b5fec710ac23b669fe3ed8c41e02b2fb17854d6b44f727f5379b`; its test SHA-256 is `24f33d4f3fb94568883038f4abc1836ca3a8f663162e05ea4f9077812a1cc882`. It rejects non-real inputs but retains v1 boundary behavior; neither post-freeze v2 candidate was included in the original data comparison.

Exact working-file-byte hashes are sensitive to Windows line-ending conversion; use `git -c core.autocrlf=false` for the checkout and staging of the frozen source, as in Phase 6C. No raw ECG arrays, individual annotation export, private custody manifest or credentials are intended for Git; the freeze contains development record identifiers required to reproduce the allowlisted selection, not the private reserved partition.
