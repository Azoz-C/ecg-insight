# Phase 6C-R follow-up — consolidated report

This report combines the seven Phase 6C-R follow-up deliverables. The frozen configuration and aggregate result are separate machine-readable artifacts.

## Contents

- [Executive handoff](#executive-handoff)
- [Full-beat QRS safety](#qrs-fullbeat-safety)
- [Evaluator repair](#evaluator-repair)
- [Expert adjudication plan](#adjudication-plan)
- [Development protocol](#development-protocol)
- [Development comparison](#development-comparison)
- [Verification](#verification)


## Executive handoff

**Status: engineering follow-up complete with remaining scientific limitations.**

**Independent scientific evaluation: BLOCKED.**

This follow-up strengthens the full-beat contracts around the existing QRS boundary proposal, repairs evaluator failure isolation and audit accounting, preserves the frozen Phase 6C-R v1 results, and runs a new prospectively frozen development comparison. All 36 planned record-leads completed with no baseline or candidate-stage failure. The production application remains on `dwt_cwt_onset`; no production, frontend, assistant or historical evidence was edited.

| Research method | Disposition | Evidence |
|---|---|---|
| Full-beat QRS slope candidate | **RETAIN_FOR_FURTHER_RESEARCH** | In 330 eligible references, pooled onset median stayed 10 ms and p95 improved 45.9→38 ms; offset median/p95 improved 10/54→8/46 ms; QRS duration 22/58→20/52 ms. Lead-I duration median regressed 12→16 ms. It also retains baseline when current/adjacent morphology conflicts. It is not qualified for production or clinical use. |
| P/T close-competition v2 | **RETAIN_FOR_FURTHER_RESEARCH** | Corrected the demonstrated close-peak suppression behavior, retaining baseline on 7 P and 20 T close competitors (plus 4 wider T ambiguities). Availability matched v1, but there is no P/T reference accuracy evidence. |
| P/T extremum v1 | **REVISE** | Development relocations are frequent, and post-freeze testing found a close-peak ambiguity. Preserve its historical result; do not treat its relocations as accurate. |
| Intervening-slope association diagnostic | **REVISE** | Flags 13 of 390 contexts; 316 had no high-slope event and 61 were unavailable. It remains uncalibrated; valid steep T activity can flag and low-slope missed beats can escape. |

The repository contains no clinician-adjudicated P/T-to-beat examples. The [adjudication plan](#adjudication-plan) records what is needed, but it is a plan, not an expert review. P/T accuracy and PR, QT and P-duration errors therefore remain `NOT_EVALUABLE`. LUDB remains `DEVELOPMENT_OR_DESCRIPTIVE_ONLY`; only the existing allowlisted development subset is used, and the reserved cohort is not opened.

See [QRS safety](#qrs-fullbeat-safety), [evaluator repair](#evaluator-repair), [protocol](#development-protocol), [comparison](#development-comparison), and [verification](#verification). The v2 freeze and aggregate result are separate machine-readable files and are not replacements for Phase 6C-R v1.

The next scientific step requiring an outside participant is qualified clinician adjudication of prespecified allowlisted development P/T-to-beat relationships under the documented blinding, provenance and disagreement procedures; this material is not presently available. Next, revise the QRS candidate for the observed lead-specific regressions and use a new versioned freeze for any further comparisons. Independent evaluation still requires a separate eligible cohort, verified subject grouping, independently enforced custody, qualified references, and prospectively approved acceptance criteria. No accuracy promotion or production change is implied.


## Full-beat QRS safety

`qrs_fullbeat_slope_v1` composes the Phase 6C-R original-grid slope-envelope proposal with the research-only real-input adapter and Phase 6C structural source/beat guard. It verifies same channel and qualified span, source-observed mask, complete baseline timestamps, same detected R anchor and neighboring R context before considering a proposal. It checks every available current-beat P onset/peak/offset lies before QRS onset, Q peak lies within onset-to-R, S peak within R-to-offset, and T onset/peak/offset lies after QRS offset. It also checks all available previous-beat T and next-beat P landmarks, so short-RR overlap cannot be silently crossed. Conflicts retain the already guarded baseline and an audit reason.

Only accepted original-grid changes update QRS boundary times and the qualified filtered amplitude at the new point. Dependent PR, QRS duration, QT and P duration are recomputed only if each metric and its original endpoints were already complete; unavailable values are never revived. If recomputed endpoints are absent, unordered, nonfinite or cross an unobserved sample, the affected metric is made unavailable. Region aggregates are withheld rather than carried forward stale. A per-beat refiner exception leaves that beat's guarded baseline in place and is counted. Nothing is merged into the API or production beat stream.

This establishes structural handling only. Available P/T landmarks can themselves be assigned to the wrong cycle after missed R, and candidate morphology can be wrong despite valid order and samples. The upstream onset/offset estimator has mixed exploratory QRS errors, and full-beat safety does not establish that relocated boundaries match expert references. See synthetic safety tests and the bounded v2 results in the consolidated report.


## Evaluator repair

The v1 evaluator computed baseline and references before its candidate stages but wrapped record processing in a broad exception handler. A later candidate or reporting exception could therefore mark the record as a processing failure and replace otherwise successful baseline observations. It also counted only some P/T audit entries, omitting reason-only guard entries.

The v2 evaluator completes and appends baseline/reference events before entering independent candidate stages. Each QRS, P/T v1, P/T v2 and intervening-activity stage has its own error accounting and timer. A failed optional stage cannot discard the baseline or the other candidates. QRS proposals are applied to the corresponding baseline beat identity only after validation; candidate exceptions leave values unavailable for that method, with no candidate-only recovery. The evaluator validates each output's lead and exact beat keys. P/T guard reason-only entries are counted with explicit `guard:<field>:<reason>` categories. It exports only aggregate counters, per-lead QRS summaries and aggregate shifts/reasons; record IDs, event positions, annotations and waveforms are not serialized.

Source or reference parsing failures are counted separately. When annotation parsing fails, the QRS denominator is unknown and cannot be imputed as zero. When parsing succeeds but baseline fails, eligible references remain in the denominator with unavailable predictions. This distinction is preserved in the frozen result.


## Expert adjudication plan

**Status: not performed; no expert-linked P/T-to-QRS references are available in the repository.** LUDB's individually annotated wave groups do not by themselves establish same-beat relationships. A research heuristic, synthetic waveform, or previously used QTDB record must not be described as a clinician-adjudicated new reference. Until an authorized qualified expert completes review, P/T landmark accuracy requiring wave identity and PR, QT and P-duration reference errors remain `NOT_EVALUABLE`.

An authorized custodian can arrange a blinded development-only review of prespecified allowed record-lead sequences. Use the existing approved development allowlist, not the provisional LUDB reserved cohort. The review environment must protect original waveforms and annotations, avoid public or model-provider transmission, and keep raw data, annotation exports and individual-level decisions outside Git. No re-identification should be attempted. The selection rules, sample identities, provenance, scoring form, signal display scale and uncertainty categories must be fixed before adjudication and retained securely. If a future independent cohort is used, its custodian, access and subject grouping require a separate plan; this development review does not establish independence.

For each candidate beat and lead, an appropriately qualified reviewer should independently inspect the observed waveform with sufficient neighboring-cycle context and original lead-specific annotations while blinded to candidate algorithm identity and predictions where practical. Record whether the P and T groups belong to that QRS as `supported`, `absent`, `ambiguous`, `not_assessable`, or `unsupported_pattern`, and specify confidence/uncertainty and rationale without forcing an answer. Record qualified source-grid endpoints only when the reviewer can support their identity and mark uncertainty or disagreement explicitly. Missing, absent, ambiguous and uninterpretable references must retain different denominators. Generic QRS markers must not be presented as separately annotated anatomical R peaks.

Prefer independent review by at least two qualified adjudicators and prespecify an adjudication procedure for disagreements; record both original judgments and the final consensus, and do not resolve disagreement merely by selecting the algorithm-favorable interpretation. Record the actual reviewer qualifications and independence; no review is complete until an authorized person has actually provided and signed off the decisions. Define any temporal correspondence rule, matching, clustering, threshold choices and handling of unresolved cases prospectively before comparing predictions. The results of that review are still exposed development evidence, not independent scientific or clinical validation.


## Development protocol

### Purpose and status

This bounded, exposed-development comparison checks a revised full-beat QRS candidate, the two separately versioned P/T candidates from Phase 6C-R, and the separate intervening-activity diagnostic. It does not qualify P/T accuracy, physiology, clinical performance or independent generalization. No expert-adjudicated P/T-to-QRS reference examples exist in project evidence; see [adjudication plan](#adjudication-plan). Therefore P/T landmark accuracy and PR/QT/P-duration reference errors stay `NOT_EVALUABLE`. LUDB remains `DEVELOPMENT_OR_DESCRIPTIVE_ONLY` due to NeuroKit2 upstream exposure; do not inspect or use its reserved partition.

Before v2 accesses any waveform, create `development-freeze-v2.json` from source and dependency bytes, selected development-manifest identities, data/official-manifest hashes, candidate configuration, processing settings, runtime, NeuroKit source, and optional model-file identities. The evaluator must refuse any mismatch. It uses the same deterministic selection as the prior Phase 6C-R run: first 12 distinct record IDs in preserved development-manifest order, all three prespecified leads I, II and V1, in that order, 5,000 samples at 500 Hz for each 10-second input. This preserves record grouping, not subject independence. Every header, waveform and selected-lead annotation file must match the official source checksum before processing. Missing source/annotation loads are failures with unknown QRS reference denominator; do not silently assert zero annotations.

Use the existing allowlist, source-provenance checks, `ProcessingConfig`, qualified filtering, and production R sequence. The frozen comparator is the application-selected `dwt_cwt_onset` with pinned NeuroKit2. Baseline events and their denominator are finalized before optional candidates execute. Candidate failures are counted independently and may not replace or erase the baseline or another candidate result. The QRS candidate is `qrs_fullbeat_slope_v1`, which wraps the frozen local slope-envelope proposal with source/lead/span checks, available current- and neighboring-beat landmark ordering, interval recomputation only for previously available endpoints, and withheld region summaries. P/T candidates are `pt_detrended_extremum_v1` and `pt_detrended_extremum_close_competition_v2`, each run separately. The intervening-slope diagnostic remains a separate uncertainty-only stage. Do not make a combined multi-candidate method.

### Reference and endpoint rules

Eligible references are same-record, same-lead structurally parsed QRS groups with complete observed support. They are provisional LUDB structures; generic `N` is not a separately adjudicated anatomical R. Match each detected R by the existing Phase 6B one-to-one degree-one rule within inclusive reference QRS endpoints. Ambiguous and unmatched references remain in the eligible denominator. Baseline failure after parsing keeps references as unavailable. If reference parsing fails the denominator is unknown and the record-lead failure is reported separately. A failed candidate never hides a successfully computed baseline.

For QRS onset, offset and duration, report eligible, matched and available counts, coverage, median and linear p95 absolute error, mean signed error, own-method and common-case metrics, baseline-only/candidate-only counts, casewise better/worse counts, lead-stratified results, shifts and reasons. Include failures and fallbacks in accounting. Descriptive events are clustered within record and lead; no independence claim, significance test or clinical tolerance is asserted from this 12-record sample.

For each P/T candidate separately, report baseline, candidate and common available predictions; relocations and signed shifts by lead; retained/rejected/unavailable counts and detailed audit reasons. Do not infer annotation pairing by nearest neighbor or temporal order. P/T accuracy and interval reference errors remain explicitly not evaluable. Individual sample coordinates, reference annotations, record-level beat output and raw signal are transient only and are not serialized. The aggregate file must omit record IDs and event coordinates.

### Test isolation and reproducibility

Unit tests exercise invalid current/adjacent ordering, short RR overlap, unsupported spans and provenance, duplicate or shifted source indices, interval recomputation, no revival of missing metrics, candidate-specific injected exceptions, complete baseline retention, and reason-only guard audit entries. These synthetic checks are engineering behavior, not ECG reference accuracy. Run the selected previous Phase 6C-R and Phase 6C/6B reference/validity/delineation regressions, Ruff, and offline lock consistency without changing production source. Use `AI_PROVIDER=none` and the existing Python 3.13.14 environment. Do not install or modify NeuroKit; do not rerun other historical campaigns.

Report wall time by preprocessing/baseline/candidate, Python `tracemalloc` separately from Windows process working set/RSS, platform, and missing optional research-only model files. Preserve the v1 Phase 6C-R freeze and results byte-for-byte; v2 receives its own freeze/output and cannot overwrite either v1 or the previous Phase 6C-R artifacts. Exact source hashes require Windows checkout with `core.autocrlf=false`. The independent-custodian requirement remains separate and unsatisfied.


## Development comparison

The preregistered run used the first 12 manifest-ordered records from the existing LUDB development allowlist, each on leads I, II and V1: **36 record-leads, 5,000 samples each, 500 Hz**. The v2 freeze was created before record loading and pins the exact record selection, source/test/protocol hashes, dependencies, manifests, NeuroKit source, processing configuration and optional research-model absence. The existing v1 freeze and output were not changed. This is exposed exploratory development data; records are not independently held out and leads/beats within a record are correlated.

There were **390 detected beats**, **330 complete structurally interpretable QRS references**, **327 degree-one R matches**, three unmatched references, 63 unmatched detected beats, zero ambiguous references, zero parser rejections, and all 36 record-leads processed. No source, baseline or optional-candidate processing failure was recorded. QRS reference semantics remain provisional; the generic LUDB marker is not expert-adjudicated anatomical R. P/T same-beat references were not constructed.

### QRS comparison

Errors below are milliseconds. Coverage denominator is all 330 eligible references, including unmatched references. Median/p95 are absolute errors; signed mean is the mean prediction-minus-reference error. `Better/worse` compares absolute errors on the 321 common-qualified cases; equal cases are omitted from those counts. No inferential test or clinical threshold was applied.

| Endpoint | Baseline coverage | Full-beat v2 coverage | Baseline median / p95 / signed mean | Full-beat v2 median / p95 / signed mean | Common better / worse / equal |
|---|---:|---:|---:|---:|---:|
| QRS onset | 322/330 (97.58%) | 321/330 (97.27%) | 10 / 45.9 / +2.27 | 10 / 38 / +2.34 | 90 / 87 / 144 |
| QRS offset | 321/330 (97.27%) | 321/330 (97.27%) | 10 / 54 / −11.34 | 8 / 46 / −9.21 | 121 / 47 / 153 |
| QRS duration | 321/330 (97.27%) | 321/330 (97.27%) | 22 / 58 / −13.62 | 20 / 52 / −11.55 | 117 / 64 / 140 |

The candidate's onset median is unchanged while the p95 falls 7.9 ms; offset median falls 2 ms and p95 8 ms; duration median falls 2 ms and p95 6 ms. These aggregate changes hide subgroup differences. On lead I, duration median worsened from 12 to 16 ms and onset p95 from 30 to 32.8 ms. Lead II onset median worsened 8 to 10 ms, with p95 improving 54 to 48 ms. Lead V1 showed the largest change: onset median/p95 22/36 to 12/32 ms, offset 16/54 to 8/53.4 ms, and duration 38/61.4 to 26/49.4 ms. Full per-lead and common-subset statistics are in [development-results-v2.json](development-results-v2.json).

On the 390 detected beats, 345 had baseline QRS pairs available to evaluate; 45 were unavailable after the existing source/beat guard. The refined pair was accepted on **201** beats. Onset moved in 201 (81 earlier, 120 later), with maximum absolute shift 38 ms; offset moved in 187 (57 earlier, 130 later), maximum 38 ms. The remaining proposals were retained for ambiguous slope (1), search limit (30), order/span conflict (1), P-offset conflict (3), Q-peak conflict (95) or S-peak conflict (14). Conflicts retain the guarded baseline; they do not create candidate-only estimates. The guard's dependency on available P/Q/S/T coordinates and prior R detections cannot prove physiological identity.

By lead, QRS duration median/p95 absolute error was: I **12/58 → 16/58 ms**; II **12/57.4 → 12/47.4 ms**; V1 **38/61.4 → 26/49.4 ms**. This supports **RETAIN_FOR_FURTHER_RESEARCH**, not promotion: the bounded structural QRS comparison shows a modest aggregate reduction in conditional error and a clear lead-I duration regression. Broader, independently adjudicated development evidence and improved evaluation isolation remain needed.

### P/T candidates and association diagnostic

Baseline peak availability across 390 detected beats was **336 P / 329 T**. P/T v1 availability was **311 P / 299 T**; close-competition v2 availability was also **311 / 299**. Thus v2 did not recover coverage and does not improve accuracy claims. v1 relocated **265 P** and **261 T** peaks. v2 relocated **258 P** and **243 T**, retaining the baseline for seven close competing P extrema and 20 close competing T extrema, plus four T cases with the v1 wider competing-extrema rule. The change reduces relocations by **7 P / 18 T** while preserving availability. v1/v2 shift distributions and detailed guard reasons are machine-readable in the aggregate result.

Neither P/T candidate has a qualified same-wave reference in this sample. P/T onset, peak, offset, PR, QT and P-duration timing errors remain **NOT_EVALUABLE**. LUDB wave groups cannot be treated as the nearest beat's truth. The separate signal-slope diagnostic reported 13 suspicious, 316 without high-slope activity and 61 unavailable contexts (390 beats total); these are flags, not adjudicated missed or extra beats. Synthetic evidence documents both false flags and missed low-slope cases.

### Runtime and limitations

The run took **217.65 s wall time**: preprocessing 145.64 s, baseline delineation 36.78 s, full-beat QRS stage 2.74 s, P/T v1 3.14 s, P/T v2 3.34 s and association diagnostic 0.43 s. Python `tracemalloc` peak was **65,159,271 bytes**; it does not measure native memory or process RSS. Platform and exact source/result identities are recorded in the freeze and verification report. Missing optional research-only quality models generated repeated warnings and fallback; their absence was pinned in the freeze. This small run is not a production capacity benchmark.

The v2 evaluator preserved all baseline/reference denominators and no optional-stage failures occurred. Clinician-adjudicated P/T-to-beat identity is still unavailable. LUDB remains exposed by upstream algorithm development and cannot serve as an untouched test cohort. These descriptive data cannot establish a clinically accurate algorithm or satisfy independent evaluation gates.


## Verification

Starting commit: `0ac287d02fc9a405e9d909586fcdb6bca1dd1cad` on the clean Phase 6C-R branch. Work continued in `codex/priority6-phase6cr2`. The original workspace stays on `codex/priority6-phase6br`; its viewer SHA-256 is still `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` and remains unstaged. These statements are specific to the inspected local worktrees.

| Check | Result |
|---|---|
| New full-beat / evaluator synthetic tests | **19 passed**, two dependency deprecation warnings. Includes short-RR adjacent T/P overlap, current P/Q/S/T ordering, missing-value preservation, dependent interval recomputation, source/channel/span/timestamp contracts, exception behavior and reason-only audit counts. |
| Phase 6C-R and focused earlier compatibility suite | **208 passed**, four warnings. This includes prior Phase 6C-R QRS, P/T v1/v2, association and evaluator tests; Phase 6C guard/disagreement/evaluation; Phase 6B parser; Phase 6B-R association; measurement validity; and delineation. Warnings: two Starlette/AnyIO deprecations and two expected NumPy warnings for pre-existing infinite-signal fixtures. |
| Ruff | Passed on `backend/research/priority6cr2` and both new test modules. |
| Offline lock | `uv lock --check --offline` passed (74 packages resolved; no dependency edits). Lock check used Python 3.14.4, tests/evaluation used Python 3.13.14. |
| Frozen v2 identities | Freeze created before v2 waveform access, then revalidated after the run with no recording reads. SHA-256 `ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e`. Result SHA-256 `935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7`. It pins source/test/protocol bytes, manifests, exact development selection, versions, NeuroKit source, processing settings and optional model-file state. |
| Application and historical integrity | Production delineator still hashes to `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f`; detector `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987`; source validity `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db`; qualified processing `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc`; lock `c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da`. Git diff against starting commit contains no edits to production app, frontend, any earlier Priority 4/6 documents, frozen outputs, or Phase 6C-R v1 files. API route still selects `dwt_cwt_onset`. |
| Development boundary | V2 opened only the first 12 allowlisted development records on leads I/II/V1 after checksum validation. No reserved signal or annotation was read by this workflow; no acquisition, repartitioning, or model promotion occurred. No independent custody claim is made. |

The isolated checkout lacks `butqdb-sqi-v2-research.json` and `challenge2017-noise-sqi-v1.json`. The quality subsystem logged repeated missing-model warnings and used its existing fallback. Their absence was included as `null` in the pre-run freeze; no processing failures resulted. Runtime was 217.65 seconds; Python `tracemalloc` peak was 65,159,271 bytes, not RSS. The run platform was Windows 11 build 26200 / AMD64 Family 23 Model 24 Stepping 1. No final process-RSS peak was measured; these timings do not establish service capacity.

No clinician-adjudicated P/T identity material exists in the repository; the adjudication plan remains an external task. No raw waveform, individual annotations, private reserved manifest, or credentials were intentionally committed. Prior Phase 6C-R results stay byte-identical; the new v2 output has a separate filename and freeze. Windows source-byte reproducibility uses `core.autocrlf=false` as documented in the Phase 6C-R report.
