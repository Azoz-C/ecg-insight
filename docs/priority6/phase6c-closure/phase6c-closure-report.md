# Priority 6C Final Engineering Closure

**Engineering status: PHASE_6C_ENGINEERING_CLOSED_WITH_LIMITATIONS**
**Independent scientific evaluation: BLOCKED**
**Research candidate promotion: NOT_AUTHORIZED**

This report combines the five Phase 6C closure deliverables into one document. It preserves the complete candidate register, exploratory results, reproducibility record, final engineering decision and actionable Phase 6D handoff. The original five documents remain in the preceding Git commit; this consolidated report is their single current reference. Earlier Phase 6A through Phase 6C-R reports, freezes and results remain separate and unchanged.

## Contents
- [Candidate register](#candidate-register)
- [Consolidated scientific results](#consolidated-scientific-results)
- [Reproducibility and integrity](#reproducibility-and-integrity)
- [Final engineering closure](#final-engineering-closure)
- [Phase 6D scientific-readiness handoff](#phase-6d-scientific-readiness-handoff)

<a id="candidate-register"></a>
## Candidate register

### Scope and disposition rule

This register consolidates original Phase 6C, Phase 6C-R v1, and the Phase 6C-R follow-up v2. It does not replace their reports or alter frozen results. Historical dispositions are distinguished from later-version closure dispositions. These classifications describe research eligibility only; no candidate is authorized for production promotion.

### Candidate inventory

| Candidate and source identity | Mechanism and capability | Evidence, coverage and limitations | Historical decision → closure decision |
|---|---|---|---|
| **rr_midpoint_guard_v1** — [guards.py](../../../backend/research/priority6c/guards.py), SHA-256 4f336d322ebe238bc579c0891a5edfd2ae53464eed1e9411ea00801a6f081eab | Post-processes a frozen baseline using same-lead detected R context, midpoint ownership, reuse, order, source-span and observed-sample checks. It does not relocate landmarks; conflicts become unavailable with reasons. | Synthetic tests demonstrate specified structural rejection. A known synthetic missed-R example still passes with a wrong-cycle T/QT candidate. In 72 matched development QRS references, guarded P availability fell 67→63 and T 71→62. P/T correctness is not evaluable. | Original: **RETAIN_FOR_FURTHER_RESEARCH** → **RETAIN_FOR_FURTHER_RESEARCH** as a structural guard only. |
| **qrs_disagreement_guard_v1** — [qrs_disagreement.py](../../../backend/research/priority6c/qrs_disagreement.py), SHA-256 14f4c111bc27a0e6b57655457fdc6396c0d806ac1d04fd07f5dfd876ad5c2fd7 | Keeps hybrid onset only when same-beat DWT onset meets the frozen 8 ms research agreement condition and support checks. It does not relocate a boundary. | In its 72-reference run, onset and QRS-duration coverage each fell 71/72→57/72; onset p95 rose 29→36.8 ms. On common cases it reproduces baseline because no boundary is moved. | Original: **REVISE** → **REVISE**; preserve as a historical disagreement/abstention experiment. |
| **Selective abstention and audit behavior** — [guards.py](../../../backend/research/priority6c/guards.py), same source identity as above | Makes rejected measurements unavailable, records transient machine-readable reasons, preserves original points and prevents stale region summaries. It is not a calibrated confidence model. | Synthetic structural contracts passed. More abstention reduces coverage; it does not prove physiological correctness and the missed-R counterexample remains. | Original: **RETAIN_FOR_FURTHER_RESEARCH** as an engineering mechanism → same. |
| **T-latency expression probe** — [pt.py](../../../backend/research/priority6cr/pt.py), SHA-256 b862abe524cab4c5ee11cd9ef3995d7d6791bcbafe21fbd7b6704f6cb53da511 | A controlled numerical probe compares a signed latency expression with an absolute-deviation expression. It is not a replacement delineator and did not edit NeuroKit2. | It shows expressions can rank synthetic peaks differently. No ECG accuracy result or defensible P/T identity reference supports either expression. | Original: **NOT_EVALUABLE** → **NOT_EVALUABLE**. |
| **QRS slope-envelope refiner v1** — [qrs.py](../../../backend/research/priority6cr/qrs.py), SHA-256 dd76d33d6de230ec7b5e87cd7835bc6f06ca5a54d39dfc59c080b5f5a1157511 | Actively proposes original-grid onset and offset changes from a moving absolute-derivative envelope around baseline boundaries; otherwise keeps guarded baseline. | In the 12-record, 3-lead exploratory comparison, offset median/p95 improved 10/54→8/32 ms at unchanged 321/330 coverage. Onset median worsened 10→16 ms and lead-I onset p95 worsened 30→56.6 ms. It lacked complete-beat order protection and v1 input validation. | Original: **REVISE** → **REVISE**; preserve its mixed results unchanged. |
| **QRS real-input wrapper v2** — [qrs_v2.py](../../../backend/research/priority6cr/qrs_v2.py), SHA-256 8425a0c417b5b5fec710ac23b669fe3ed8c41e02b2fb17854d6b44f727f5379b | Adds strict type/shape rejection before delegating valid real-valued inputs to v1. It does not change localization. | Eight synthetic tests cover rejected inputs and unchanged valid-input delegation. No separate development comparison was run for the wrapper; v1 localization regressions remain. | Original: **REVISE** → **REVISE** as an input adapter, not an accuracy candidate. |
| **pt_detrended_extremum_v1** — [pt.py](../../../backend/research/priority6cr/pt.py), SHA-256 b862abe524cab4c5ee11cd9ef3995d7d6791bcbafe21fbd7b6704f6cb53da511 | Detrends between baseline wave boundaries and can actively move a P or T peak to a local absolute extremum. It does not move wave boundaries. | V1 moved 265 P and 261 T peaks; availability was 311 P/299 T versus baseline 336/329. A synthetic close-peaks case exposed a false unambiguous selection because minimum-distance suppression hid a competitor. Accuracy is not evaluable. | Original: **REVISE** → **REVISE**; retain v1 output as historical only. |
| **intervening_slope_diagnostic_v1** — [association.py](../../../backend/research/priority6cr/association.py), SHA-256 41a7a2a6f26ba39ad25ff1665564871082dbb9ff24bb8dba7c40d9377d30ec39 | Flags steep signal activity between QRS offset and baseline T offset or an already detected R. It does not insert an R or change the beat sequence. | Synthetic construction detects a steep missed-R-like event and an extra detected R; a valid steep T can flag, and a low-slope missed beat can escape. V2 flagged 13/390, found no high-slope event in 316, and marked 61 unavailable. These are not missed-beat truth. | Original: **REVISE** → **REVISE** pending adjudicated development examples. |
| **pt_detrended_extremum_close_competition_v2** — [pt_v2.py](../../../backend/research/priority6cr/pt_v2.py), SHA-256 91544aba1c3472c5fa6c6070b3cacbc2da4f0925ecf9185cd42ed7f951efc959 | Checks close competitors before peak-distance suppression and retains guarded baseline on ambiguous close extrema. It can actively relocate peaks in other cases. | It fixes the defined synthetic close-peak case. V2 moved 258 P and 243 T peaks; retained baseline on 7 close P, 20 close T and 4 wider multiple-extrema T cases. Availability stayed 311 P/299 T; no reference accuracy is established. | Original: **RETAIN_FOR_FURTHER_RESEARCH** → **RETAIN_FOR_FURTHER_RESEARCH**, only for future reference-qualified work. |
| **qrs_fullbeat_slope_v1** — [qrs_fullbeat.py](../../../backend/research/priority6cr2/qrs_fullbeat.py), SHA-256 81a1319f0a604fdbaef9419a0d9cb4ef1bbf35ae32542deb9677997403e4a90e; frozen evaluator configuration calls it **fullbeat_qrs_v2** | Composes the real-input proposal with current/neighboring beat, same-R, same-lead, same-span, observed-support and full-beat order checks. It can actively relocate boundaries; otherwise it retains guarded baseline with a reason. | V2 accepted relocation on 201/345 available baseline pairs; candidate had one fewer QRS-onset result. Pooled onset median/p95 was 10/45.9→10/38 ms, offset 10/54→8/46 ms, duration 22/58→20/52 ms. Lead-I duration median regressed 12→16 ms. References remain provisional. | Follow-up: **RETAIN_FOR_FURTHER_RESEARCH** → **RETAIN_FOR_FURTHER_RESEARCH**. No production promotion. |

### Computational overhead evidence

The original Phase 6C and Phase 6C-R reports did not isolate per-candidate runtime for the midpoint guard, disagreement guard, abstention bookkeeping, T-latency probe, slope-envelope v1, real-input wrapper v2, or v1 intervening-slope diagnostic. Do not infer those costs from the later combined run. In the frozen v2 run, stage totals were full-beat QRS 2.74 s, P/T v1 3.14 s, P/T v2 3.34 s and intervening-activity diagnostic 0.43 s, over 36 record-leads; baseline delineation was 36.78 s and total wall time 217.65 s. The QRS stage includes its wrapper and full-beat checks, so it is not a standalone measurement of qrs_v2 or qrs.py. Python tracemalloc peak was 65,159,271 bytes for the run, not process RSS. These small-run times do not establish production performance or capacity.

### Cross-candidate conclusions

- The selected production-facing method remains **dwt_cwt_onset**. Every candidate is isolated under research packages.
- Full-beat checks establish structural behavior; they cannot prove that an ordered, observed waveform is the correct physiological wave.
- Midpoint ownership does not fix missed R peaks. A documented synthetic wrong-cycle T/QT case still passes.
- P/T relocation exists as an engineering operation. P/T accuracy, PR error, QT error and P-duration error remain **NOT_EVALUABLE** because no clinician-adjudicated same-wave/same-beat reference examples exist.
- Full-beat QRS results show modest pooled descriptive changes with lead-specific regression. Keep the method research-only and revise only in a new versioned study.
- V1/v2 reports, freezes and outputs remain separately preserved under [Phase 6C](../phase6c/), [Phase 6C-R](../phase6cr/) and [Phase 6C-R follow-up](../phase6cr2/).

<a id="consolidated-scientific-results"></a>
## Consolidated scientific results

### Classification boundary

All results below are exploratory development findings from exposed LUDB data, not independent validation, clinical accuracy or statistical significance. LUDB remains **DEVELOPMENT_OR_DESCRIPTIVE_ONLY** because NeuroKit2 0.3.0 used it in upstream parameter development. The provisional reserved cohort was not used and is not an untouched test set. The previously evaluated 105 QTDB records are also exposed.

### Latest frozen QRS comparison

The v2 aggregate [development-results-v2.json](../phase6cr2/development-results-v2.json) and pre-run [freeze](../phase6cr2/development-freeze-v2.json) were reconciled for this closure. The run used the first 12 manifest-ordered development records, leads I, II and V1, 500 Hz. All 36 planned record-leads completed.

There were 390 detected beats, 330 complete structurally interpretable QRS groups, 327 degree-one detected-R matches, three unmatched references, 63 unmatched detections, zero ambiguous matches, zero parser rejections, zero source/baseline/optional-candidate failures, and zero ineligible-support groups. LUDB's generic QRS marker is not an expert-labeled anatomical R/Q/S peak. Matching and QRS reference semantics remain provisional.

Errors are milliseconds. Coverage denominator is all 330 eligible references. Median and p95 are absolute errors; signed mean is prediction minus reference. Common better/worse/equal counts compare absolute error on 321 cases where both methods produced the endpoint(s).

| Endpoint | Baseline coverage | Candidate coverage | Baseline median / p95 / signed mean | Candidate median / p95 / signed mean | Common better / worse / equal |
|---|---:|---:|---:|---:|---:|
| QRS onset | 322/330 (97.58%) | 321/330 (97.27%) | 10 / 45.9 / +2.27 ms | 10 / 38 / +2.34 ms | 90 / 87 / 144 |
| QRS offset | 321/330 (97.27%) | 321/330 (97.27%) | 10 / 54 / −11.34 ms | 8 / 46 / −9.21 ms | 121 / 47 / 153 |
| QRS duration | 321/330 (97.27%) | 321/330 (97.27%) | 22 / 58 / −13.62 ms | 20 / 52 / −11.55 ms | 117 / 64 / 140 |

For onset, the common set is 321; baseline has one baseline-only result and candidate has no candidate-only result. Offset and duration each have 321 baseline/candidate/common results.

### Lead-stratified results

Each lead had 110 eligible groups. Each endpoint had 107 results per method except lead-II onset (baseline 108, candidate 107). Match counts were I=109, II=110, V1=108.

| Lead | Endpoint | Baseline median / p95 (n) | Candidate median / p95 (n) | Common better / worse / equal |
|---|---|---:|---:|---:|
| I | Onset | 6 / 30 (107) | 6 / 32.8 (107) | 11 / 25 / 71 |
| I | Offset | 10 / 57.4 (107) | 12 / 53.4 (107) | 20 / 22 / 65 |
| I | Duration | 12 / 58 (107) | 16 / 58 (107) | 18 / 25 / 64 |
| II | Onset | 8 / 54 (108) | 10 / 48 (107) | 27 / 19 / 61 |
| II | Offset | 4 / 30 (107) | 4 / 30 (107) | 17 / 20 / 70 |
| II | Duration | 12 / 57.4 (107) | 12 / 47.4 (107) | 25 / 20 / 62 |
| V1 | Onset | 22 / 36 (107) | 12 / 32 (107) | 52 / 43 / 12 |
| V1 | Offset | 16 / 54 (107) | 8 / 53.4 (107) | 84 / 5 / 18 |
| V1 | Duration | 38 / 61.4 (107) | 26 / 49.4 (107) | 74 / 19 / 14 |

The clearest subgroup caution is lead-I duration median increasing 12→16 ms and onset p95 increasing 30→32.8 ms. Lead-II onset median rises 8→10 ms despite lower p95. V1 changes are larger but do not erase those regressions. This event-weighted sample has within-record/subject dependence; no inferential or clinical conclusion follows.

### Relocation, fallback and coverage

Of 390 detected beats, 345 had guarded baseline QRS pairs for candidate processing; 45 were unavailable. The candidate pair was accepted on 201/345. Baseline was retained for: proposal beyond search limit 30, Q-peak conflict 95, S-peak conflict 14, P-offset conflict 3, ambiguous slope/noise 1, and order/span conflict 1. These reasons plus 201 accepted pairs sum to 345.

Across 345 proposed pairs, onset shifts were 81 earlier, 120 later and 144 unchanged, maximum absolute shift 38 ms. Offset shifts were 57 earlier, 130 later and 158 unchanged, maximum 38 ms. A shift does not itself demonstrate improvement.

Onset coverage decreased by one result, 322/330→321/330; offset and duration stayed 321/330. Candidate did not fill any baseline-only onset.

### P/T relocation and missingness

Across 390 detected beats, baseline availability was 336 P and 329 T peaks. Both P/T v1 and close-competition v2 had 311 P and 299 T. V1 relocated 265 P and 261 T. V2 relocated 258 P and 243 T, retaining baseline on 7 close competing P, 20 close competing T and 4 wider multiple-extrema T cases. V2 changed candidate decisions but recovered no availability. These are prediction and decision counts, not reference coverage or correctness.

P/T onset/peak/offset accuracy, PR error, QT error and P-duration error remain **NOT_EVALUABLE**. No clinician-adjudicated same-beat P/T examples exist in the repository. Annotation order or proximity cannot supply missing wave identity.

### Association diagnostic

The intervening-slope diagnostic marked 13/390 contexts suspicious, 316 as having no high-slope activity and 61 unavailable. These are uncalibrated signal flags. Synthetic tests show a constructed steep event detected, a valid steep T that can be falsely flagged, and a low-slope missed beat that can escape. High slope does not establish a heartbeat or R peak.

A midpoint guard also has a documented synthetic missed-R counterexample where a wrong-cycle T/QT candidate passes. Existing R anchors and coordinates remain unchanged; no diagnostic inserts a production R event.

### Runtime and prior evidence

The v2 run took 217.65 seconds: preprocessing 145.64 s, baseline 36.78 s, full-beat QRS 2.74 s, P/T v1 3.14 s, P/T v2 3.34 s and association diagnostic 0.43 s. Python tracemalloc peak was 65,159,271 bytes, not process RSS. Two optional research quality-model files were absent, were recorded as null before the run, and existing fallback was used. This small run is not a service-capacity benchmark.

Original Phase 6C used eight 10-second lead-I records. The QRS disagreement guard did not relocate and reduced onset/duration coverage 71/72→57/72. Phase 6C-R v1 showed mixed results and is preserved separately. Priority 4R's selected method remains **PARTIALLY QUALIFIED**; the prominence candidate's 2,608 ms QT versus 528 ms example followed a missed intervening R and must not be attributed to the selected hybrid without evidence. None of these new exploratory studies reverses the earlier failed gates.

<a id="reproducibility-and-integrity"></a>
## Reproducibility and integrity

### Repository identity and preservation

Closure work is isolated on branch **codex/priority6-phase6c-closure**, based directly on the Phase 6C-R follow-up HEAD **c6a49f93e266f566db6f9bba52e898226f4730af**. The Phase 6C-R v2 freeze records its research base as **0ac287d02fc9a405e9d909586fcdb6bca1dd1cad**. The closure branch was not based on the earlier Phase 6C-only commit. The branch was clean when created.

The original user worktree remains on its existing branch with a user-owned modification to frontend/components/ecg/ecg-viewer.tsx and pre-existing untracked Phase 6B files. Its viewer hash is **c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9**. Closure work did not edit, stage or commit that tree. No branch or worktree was deleted or rewritten. Relevant local refs at audit time were: phase6a and phase6b at 314447a02faac5b0686767bb6400d23f5ce48948; phase6b-finalization at de5254b50f0064c4a838e8eb09b8a3fd0e1d78da; phase6br at 48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e; phase6c at 09aeb76f8445cb5a84121667bc4941442dcb7f31; phase6cr at 0ac287d02fc9a405e9d909586fcdb6bca1dd1cad; and phase6cr2/this closure branch at c6a49f93e266f566db6f9bba52e898226f4730af. The original worktree is the only pre-existing dirty repository tree: its viewer is modified and the Phase 6B research package, two Phase 6B test files and Phase 6B reports are untracked there. The preserved worktree inventory also includes the detached Priority 5 verification worktree at f8ea17bbc10ed3dc6b23e019a08eadf0d62c19fd, the Phase 6B clean verification worktree at de5254b50f0064c4a838e8eb09b8a3fd0e1d78da, and the Phase 6C clean verification worktree at 09aeb76f8445cb5a84121667bc4941442dcb7f31.

### Frozen evidence identities

SHA-256 values were recomputed from the current files:

| Historical comparison | Freeze SHA-256 | Aggregate SHA-256 |
|---|---|---|
| Phase 6C original | 2fdd80e05d9c36a976afaa9fcd278186eb184423fc3a1719f648caa70d463823 | fdfd1ad09fbbbdd245cf45bb8a30be9de51ed872930093bf2c44d6e3727703cb |
| Phase 6C-R v1 | 335188e29b9af824954e08cf70fc7c5f512f9cf05f230c4b67b8e0e52967a5ec | c23e46dc5f6bfdf32a8ad288b2ea7510765f2b6fdd9e228233b83723071c3815 |
| Phase 6C-R follow-up v2 | ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e | 935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7 |

All three historical freeze and result files remain separately tracked. The v2 result embeds the matching freeze digest. Closure did not regenerate or alter any historical result.

A direct byte-hash audit compared each freeze source_sha256 entry with the current working file: **25/25** Phase 6C, **29/29** Phase 6C-R v1 and **34/34** v2 source/configuration entries matched. The v2 set includes production processing files, research candidates, evaluator, tests, dependency files, protocol and development-manifest identities. This verifies those source/configuration bytes; it does not reopen or reverify ECG records.

### Protected production identities

These hashes match the v2 freeze:

| File | SHA-256 |
|---|---|
| backend/app/processing/delineation.py | 0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f |
| backend/app/processing/peaks.py | 85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987 |
| backend/app/processing/validity.py | 7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db |
| backend/app/processing/qualified.py | f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc |
| backend/uv.lock | c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da |

The API route still passes method dwt_cwt_onset. No application, detector, validity, preprocessing/filter, interval formula, API, assistant, frontend or NeuroKit2 installation change is part of closure.

### Focused integration verification

- **Pytest:** 224 passed, zero failed, four warnings in 73.05 seconds. The focused suite covered Phase 6C-R2 full-beat QRS and evaluator isolation; Phase 6C-R QRS/P/T v1/v2 and association diagnostics; Phase 6C guards, disagreement and evaluator; Phase 6B parser/reference matching; Phase 6B-R structural association; measurement validity; and production delineation contracts.
- Warnings: Starlette/httpx deprecation, AnyIO BlockingPortal deprecation, and two expected NumPy warnings in existing positive/negative-infinity validity fixtures.
- The first test-launch attempt used an incorrect relative path to the reused Python environment and stopped before pytest launched. It was corrected to the established virtual environment; the actual test run completed successfully.
- **Ruff:** passed on the Phase 6C/6C-R research packages and focused tests.
- **Offline lock check:** uv lock --check --offline passed, resolving 74 packages with Python 3.14.4; no dependency changes were made.
- **AI/provider mode:** AI_PROVIDER=none. The tests did not invoke any external model provider.
- **Dataset scope:** no LUDB development scoring, acquisition, reserved partition access or waveform/annotation reading was performed for closure.
- No frontend tests were needed because frontend code was not changed.

Tests ran from this clean source worktree while reusing the already-installed virtual environment at the original workspace. This establishes focused code reproducibility under the documented environment, not a fully isolated dependency rebuild.

### Line endings and exact bytes

The historical Phase 6C-R report requests core.autocrlf=false for exact source-byte freezes. The closure worktree reports **core.autocrlf=true**. Despite that setting, all 88 source/configuration file bytes currently match the three recorded source freezes, and each frozen JSON result hash matches. Do not change the user's Git configuration as part of closure. For future exact-byte reproduction, use the documented core.autocrlf=false setting and compare both Git blob identity and working-file SHA-256; line-ending conversion can otherwise change file-byte hashes without changing intended source content.

### Evaluator behavior and limits

Source inspection and focused synthetic tests verify that the follow-up evaluator finalizes reference eligibility before optional candidates, keeps baseline and other successful candidate outputs when one optional stage fails, records candidate failures separately, retains unknown reference denominators after parser failure, counts reason-only audit entries, rejects mismatched lead/beat identities, and writes only aggregate results. The frozen 36 record-lead run had no stage failures. These behaviors protect accounting; they do not establish reference correctness or accuracy.

The absent optional quality-model files were butqdb-sqi-v2-research.json and challenge2017-noise-sqi-v1.json; their null state was part of the pre-run freeze and the existing fallback was used. No replacement model was installed or promoted.

<a id="final-engineering-closure"></a>
## Final engineering closure

### Executive conclusion

**PHASE_6C_ENGINEERING_CLOSED_WITH_LIMITATIONS**

**Independent scientific evaluation: BLOCKED**
**Research candidate promotion: NOT_AUTHORIZED**

The original Phase 6C, Phase 6C-R and follow-up engineering objectives are complete: research-only QRS/P/T relocation candidates exist, structural safety and missed-R counterexamples are documented, multi-lead exposed-development comparisons are frozen, evaluator isolation is implemented, and the source/result history is reproducible against its recorded freezes. Material localization, association, reference, independence and custody limitations remain. They prevent scientific promotion but do not block engineering-stage closure.

### Completed objectives

- Reconciled the actual follow-up HEAD and based this branch on c6a49f93e266f566db6f9bba52e898226f4730af.
- Reconciled pooled and lead-stratified QRS metrics against the v2 machine-readable aggregate.
- Preserved original Phase 6C, Phase 6C-R v1 and follow-up v2 freezes, results and reports separately.
- Audited full-beat QRS safety and evaluator failure isolation.
- Consolidated historical and current candidate decisions without rewriting prior reports.
- Verified all 88 recorded source/configuration hashes across the three freezes.
- Ran 224 focused tests, Ruff, and the offline dependency-lock check.
- Prepared a Phase 6D scientific-readiness handoff. Phase 6D implementation has not started.

### Candidate dispositions

| Candidate | Closure disposition |
|---|---|
| rr_midpoint_guard_v1 | RETAIN_FOR_FURTHER_RESEARCH as a structural guard; missed-R counterexample remains. |
| qrs_disagreement_guard_v1 | REVISE; abstains without relocating and reduces coverage. |
| Selective abstention/audit | RETAIN_FOR_FURTHER_RESEARCH as an uncalibrated engineering mechanism. |
| QRS slope-envelope v1 and input wrapper v2 | REVISE; preserve mixed v1 errors and incomplete historical contracts. |
| qrs_fullbeat_slope_v1 | RETAIN_FOR_FURTHER_RESEARCH; pooled changes with lead-I regression and provisional references. |
| pt_detrended_extremum_v1 | REVISE; known close-competitor counterexample. |
| pt_detrended_extremum_close_competition_v2 | RETAIN_FOR_FURTHER_RESEARCH; fixes a defined synthetic case but does not improve availability or establish accuracy. |
| intervening_slope_diagnostic_v1 | REVISE; detects some constructed cases but false flags and missed low-slope cases remain. |
| T-latency expression probe | NOT_EVALUABLE as an ECG accuracy candidate. |

No candidate is promoted or connected to the production API.

### Confirmed development findings

The latest 12-record × 3-lead comparison had 330 eligible structural QRS groups and 327 one-to-one R matches. Against these provisional references, pooled onset median/p95 was 10/45.9→10/38 ms, offset 10/54→8/46 ms, and QRS duration 22/58→20/52 ms. Baseline onset coverage was 322/330 and candidate coverage 321/330. Lead-I duration median error regressed 12→16 ms; lead-I onset p95 increased 30→32.8 ms. These are descriptive event-level results with no inferential or clinical qualification.

P/T candidates actively relocate peaks, but no clinician-adjudicated same-beat P/T references exist. P/T landmark accuracy and PR/QT/P-duration error remain NOT_EVALUABLE. P/T v2 availability matches v1 (311 P/299 T) and it relocates fewer peaks (258 P/243 T versus 265/261); this is not an accuracy improvement.

Midpoint, span, observed-support and full-beat order checks detect some structural conflicts, preserve detected R anchors, and retain guarded baseline or abstain with reasons. They cannot prove physiological identity. A missed R can shift cycle ownership; the synthetic wrong-cycle case still passes a midpoint guard. A high-slope event is a diagnostic suspicion, not an R peak.

### Remaining scientific limitations

- LUDB is DEVELOPMENT_OR_DESCRIPTIVE_ONLY for this NeuroKit2 pipeline due to upstream use; its provisional reserved partition is not an untouched test.
- All 105 QTDB records used in Priority 4R are exposed.
- P/T-to-QRS same-beat references lack qualified expert adjudication; PR, QT and P-duration error remain not evaluable.
- Real-world subject linkage and independence for a future dataset have not been established.
- Independent custodian identity, OS-enforced developer denial, auditable sealed execution and test retirement remain unresolved.
- No clinical/statistical acceptance thresholds, sample-size justification or precision requirements have been approved.
- No independent measurement evaluation or clinical validation is claimed.

### Phase 6D handoff

Begin with scientific reference qualification, not another algorithm iteration. Investigate the conditional ISP ECG delineation dataset v2 recommendation, qualify its release, provenance, rights, subjects, sampling and annotations, obtain expert review of same-beat P/T relationships, establish separately authenticated custody with tested developer denial, and approve prospective clinical/statistical criteria before any sealed scoring. See [Phase 6D handoff](#phase-6d-scientific-readiness-handoff).

### Git delivery

Branch: **codex/priority6-phase6c-closure**. Starting commit: **c6a49f93e266f566db6f9bba52e898226f4730af**. The exact closure commit is the branch HEAD recorded by Git and in the final execution handoff. The branch is local; no push or merge is authorized.

<a id="phase-6d-scientific-readiness-handoff"></a>
## Phase 6D scientific-readiness handoff

### Purpose and authorization boundary

Phase 6D is a separate scientific-readiness and reference-qualification stage. It is not authorization to tune on a sealed cohort or promote a candidate. Phase 6C closure classifies independent scientific evaluation as **BLOCKED**. This is a handoff specification; no alternative dataset is acquired or qualified here.

### 1. Investigate ISP ECG delineation dataset v2

Phase 6B-R ranked ISP ECG delineation dataset v2 as the first conditional resource to investigate ([assessment](../phase6br/alternative-datasets-assessment.md)). It is not an established independent test. Before acquisition or scoring, resolve and retain evidence for:

- Exact v2 release identifier, DOI 10.5281/zenodo.14679837, file manifest and checksums. Reconcile the 475 records in v2 metadata with 499/530 counts in earlier release/paper material.
- Original acquisition sampling rate, native signal files, units and sample grid. A 1,000 Hz rate described for model experiments does not establish native acquisition rate. Verify annotations map to original waveform samples.
- Number of distinct subjects, subject linkage, repeat/overlapping recordings, source cohort and overlap with QTDB, LUDB or other exposed development resources. Do not re-identify participants.
- Whether P/QRS/T boundaries are lead-specific, complete and native-grid; whether peaks are present; representation of absent/ambiguous waves; and encoding of beat-to-wave relationships.
- Annotation provenance: creators claim delineations by two cardiologists, but reviewer roles, independence, tooling, adjudication, uncertainty, completeness and automated assistance require verification.
- NeuroKit2, ECG Insight and other algorithm-development exposure. A missing citation is not evidence of non-exposure.
- Rights: v2 metadata lists CC BY-ND 4.0. Obtain rights review for waveforms, annotations and derived results; a paper license is not a substitute for the dataset license.

If provenance, rights, subject grouping, label semantics or overlap cannot be bounded, classify ISP v2 as development/descriptive only or reject it for independent testing.

### 2. Qualify reference semantics

A qualified ECG expert must establish which annotation endpoints represent same-lead P, QRS and T waves and which P/T groups belong to each QRS. The process must:

- Use a prespecified allowed cohort with adjacent-cycle context.
- Preserve original labels and source indices; distinguish annotated boundaries from derived estimates.
- Record supported association, absent wave, ambiguous, not assessable and unsupported pattern separately.
- Preserve uncertainty, reviewer disagreement and missing labels in denominators.
- Use independent qualified reviewers where feasible, blinded to algorithm identity and predictions, with prospective disagreement rules and documented qualifications.
- Never infer an anatomical R/Q/S from a generic QRS marker, pair nearest P/T annotations as truth, invent endpoints or choose algorithm-favorable interpretations.

Until same-beat P/T identity is qualified, PR, QT and P-duration reference errors remain NOT_EVALUABLE.

### 3. Establish independent test custody

Before sealed evaluation:

- Use an independently authenticated custodian with no shared developer account or credentials.
- Store the complete archive and sealed partition where developer identities have no direct read access, enforced by OS/infrastructure authorization.
- Test and record a developer identity's denied read attempt. An allowlist, path name, read-only bit or checksum is not isolation.
- Keep immutable partition identity, source manifest, access policy and tamper-evident logs under custodian control.
- Restrict execution to the frozen evaluator; release only prespecified aggregates.
- Define accidental exposure response, partition retirement after scoring and restrictions on later tuning.
- Do not use the provisional LUDB reserve: upstream exposure and shared-account custody disqualify it as an untouched test.

This custodian identity and denied access have not been established.

### 4. Freeze dataset-specific mapping and matching

Before candidate results are visible, specify sampling frequency, timestamp origin, integer indexing, units, lead order/polarity, filtering lineage, and the mapping of every expert label to original source samples. Define rounding, region endpoint conventions, resampling offsets and annotation uncertainty. Freeze same-lead one-to-one matching, endpoint definitions, duplicate/unmatched handling, absent/partial waves, invalid spans, boundary-limited beats and unmatched R detections. Never select a nearby landmark based on candidate error.

### 5. Obtain prospective scientific acceptance requirements

Independent clinical and statistical experts must approve the criteria before independent accuracy scoring. Resolve rather than invent:

- Intended claim and separation of software correctness, engineering qualification, experimental accuracy and clinical validation.
- Coverage/abstention, median/tail error, signed bias, false-valid outputs and failure limits by lead, rate and morphology.
- Subject-cluster uncertainty, subgroup and multiplicity handling, and reporting of unfavorable results.
- Number of independent subjects and eligible beats required for approved precision or power under clustering and missingness.
- Fixed paired-comparison and bootstrap methods, denominator/missingness rules and non-evaluable endpoints.
- Runtime, memory and source-validity safety requirements appropriate to intended use.

Clinical reference intervals are not algorithm measurement-error thresholds. This closure approves no numerical acceptance limit or sample size.

### 6. Freeze before custodian execution

Before a custodian opens a sealed cohort, hash and freeze candidate/baseline source, commit, configuration and dependencies; R anchors and processing settings; dataset version and subject grouping; partition identity; reference mapping and eligibility; matching; endpoints; statistical plan; acceptance rules; evaluation executable; allowed outputs; and custody/incident/retirement procedure.

The custodian executes the frozen protocol once. Any post-result change requires a new eligible cohort or retirement of the test set and must not be called independent confirmation.

### Carried-forward candidate limitations

The full-beat QRS candidate remains research-only after modest pooled QRS changes and lead-I regression. P/T close-competition v2 has no qualified P/T accuracy evidence and did not increase availability. Midpoint ownership still passes a synthetic missed-R wrong-cycle counterexample; the intervening-slope diagnostic has false flags and missed low-slope cases. Phase 6D must qualify exposure and references before measuring these candidates; this handoff neither selects nor promotes one.
