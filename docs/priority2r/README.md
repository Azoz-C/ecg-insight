# PHASE 1 — FREEZE

Priority #2R Phases 1–2 only. The canonical production filter/detector and Priority #1 validity behavior remain frozen. All detector comparisons below use exposed development evidence; no final candidate is selected.

**1. Repository state.** HEAD `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db`. The starting worktree was dirty with existing Priority #1, Priority #2 and Step 8 work. Its exact status is retained in [phase1-freeze.json](phase1/phase1-freeze.json); those changes were preserved. There was no reset, commit, deployment or production-code refactor in this task.

**2. Environment.** Windows 11 AMD64; Python 3.13.14, NumPy 2.5.3, SciPy 1.18.1, WFDB 4.3.1, pandas 3.0.5. Node 22.23.1/npm 11.12.1; Next 16.3.4, React 19.2.8, TypeScript 5.9.3, Playwright 1.63.0. Full versions are in [environment.json](phase1/environment.json).

**3. Frozen source and architecture.** SHA-256 for 191 protected source/configuration files is retained in [source-hashes.json](phase1/source-hashes.json); seven model/metadata hashes and the evaluator hashes are separate in [protected-systems.json](phase1/protected-systems.json). [architecture.json](phase1/architecture.json) records actual coefficients and operations. The default display path remains second-order 0.5 Hz highpass followed by prototype-order-4 0.5–40 Hz SOS forward/backward filtering. Optional Q=30 notch is disabled. Padding requirements remain 9/27 samples for those stages, 15 for the detector bandpass and 9 for optional notch. No numerical parameter changed.

**4. Priority #2 evidence.** All 2,772 inventory entries matched their stored hashes. The frozen inventory SHA-256 is `b0a304d01ef4e008f02dc1a471e27d75ad7c79fadd3cec7fe884799497634041`. Dataset archives/cache, design seal, manifests, architecture, protected sources and existing verifier all passed. The already documented Priority #2 pipeline import-order-only difference is verified by AST equivalence; Phase 1 additionally freezes its current bytes. No old evidence was regenerated or overwritten. The preserved Priority #2 decision is **REMEDIATION REQUIRED**.

**5. Data-role lock.** MIT-BIH, NSTDB, existing synthetic gaps and engineering signals are development/exposed. Future external annotated ECG databases remain quarantined and untouched. Phase 2 data access is allowlisted to the frozen inventory. No other annotated database was downloaded, opened, searched for or scored. Existing authorized regression tests ran unchanged. Public library implementation documentation was consulted only to understand SciPy mechanics. See [data-role-lock.json](phase1/data-role-lock.json).

**6. Reproduced sentinels.** Record 104/channel 0: 2,229 references, TP=1,230, FP=2, FN=999, Se=0.5518169582772544, PPV=0.9983766233766234, F1=0.7107772320138688. The fixed distance sweep reproduces 200 processable references <250 ms from new boundaries, 190 matched in full-record processing and 0 after span processing. All 256 distance-sweep waveform/peak hashes reproduce exactly. The 32 deterministic filter-error sentinel cases reproduce their saved sample arrays. Lengths 1/9/15/27 are unavailable; 28/90/180 are numerically processable. Scientific sufficiency is not implied. See [baseline-sentinels.json](phase1/baseline-sentinels.json).

**7. Regression gates.** Phase 1: backend **341 passed**, frozen evaluator **38 passed**, Playwright **20 passed**, zero flaky/skipped/unexpected browser cases. Backend Ruff, frontend typecheck/lint, optimized production build and `git diff --check` passed. Exact commands, output hashes, timings and warnings are retained in [regression-gates.json](phase1/regression-gates.json).

**8. Freeze completion.** [phase1-verification.json](phase1/phase1-verification.json) passed before variant experiments. Final Phase 2 protected-hash verification confirms the Phase 1 package, all protected source/model bytes and Priority #2 evidence are still unchanged.

# PHASE 2 — ROOT CAUSE / DEVELOPMENT

**1. Trace architecture and chronology.** [phase2-plan.json](phase2/phase2-plan.json) preceded every new variant result. The actual SHA-pinned `detect_r_peaks` function is instrumented through asserted AST transformations in a private namespace; production files and module globals are untouched. Default callbacks observe actual arrays and decisions. The trace records original/local coordinates, display/QRS/gradient/squared-gradient/integrated-energy/threshold arrays, block supports, candidates, suppression, refinement search and median, competition and final lineage. SciPy's distance-selection replay is observational and checked against the installed compiled selector on every call; the detector itself consumes actual SciPy output. See [trace-schema.json](phase2/trace-schema.json). All 96 default baseline channels are exactly equal to ordinary production and cached Priority #2 outputs; all 592 span defaults reproduce the frozen waveform/peak hashes.

The six predeclared configurations are frozen baseline, endpoint-off, original-coordinate threshold origin, initial-distance-off, refinement-off, and consistent competition-energy coordinates. The latter three were activated from actual traces in [ablation-activation.json](phase2/ablation-activation.json), before running variants. Three additional gap controls substitute known full-context display, QRS and feature arrays. No parameter sweep, model training, new numeric threshold, per-record exception or post-result variant was introduced. Candidate registration followed completion of all isolated experiments.

**2. Failure-stage definitions.** [attribution-definitions.json](phase2/attribution-definitions.json) defines one primary category per eligible reference: the first stage at which no spatially feasible candidate path remains. The opportunity set contains actual local maxima within the frozen 150 ms matching tolerance plus existing 100 ms refinement radius. These are algorithmic opportunities, not identified physiological QRS complexes. Every opportunity ID and secondary suppressed path remains auditable. The representative evidence is selected deterministically by refinement distance, entering-candidate distance and sample index. A primary stage identifies a blocking decision; only a paired ablation establishes actual recovery when a mechanism changes.

The legacy stored ID `returned_outside_tolerance` means **refinement outside tolerance**: entering candidate and selected extremum are outside tolerance. It does not imply that the extremum survived later rejection or became a returned detection. `refinement_displacement` requires an entering candidate inside tolerance and no refined opportunity inside tolerance. Excluded, flutter-excluded and observed-but-unprocessable references are separate accounting categories. FP rows retain actual decision lineage and span context; their true morphology is unavailable.

**3. Failure-stage counts.** All eligible references are classified; no primary stage is double-counted. Both stored channels are included. Gap descendants repeat underlying records/references and are not independent observations.

| primary stage | full observed | gap descendants |
| --- | --- | --- |
| below_threshold | 8920 | 52986 |
| candidate_distance_suppression | 1 | 3 |
| endpoint_rejection | 51 | 649 |
| gap_excluded | 0 | 142 |
| matched | 209662 | 1433990 |
| observed_unprocessable | 0 | 64 |
| refined_peak_competition | 54 | 304 |
| refinement_displacement | 77 | 266 |
| returned_outside_tolerance | 223 | 624 |

Complete per-record/channel/symbol counts: [failure-attribution-summary.csv](phase2/failure-attribution-summary.csv). Detailed per-reference and candidate evidence remains in ignored research storage, with hashes and regeneration recipes. Baseline misses total 9,326: 8,920 threshold, 1 initial separation, 51 endpoint, 54 refined competition, 77 refinement displacement and 223 refinement-outside-tolerance.

**4. Endpoint-rule findings.** On full records, endpoint-only removal recovers 51 references, loses none and adds 15 FP; channel 0 changes +25 TP/+7 FP, channel 1 +26 TP/+8 FP. Previously jointly matched peaks do not shift. On all 592 gap descendants it recovers 649 references; exact FP turnover and paired timing are retained separately, including false positives removed as well as added. Recovery provenance points to the actual previously rejected candidate. Endpoint removal does not change any upstream filter/feature/threshold array.

Immediate new-boundary region in the fixed 256-case distance sweep (reference and detection distances use their own denominators):

| variant | references | tp | fp | lost_matches | gained_matches | recovered_from_actual_frozen_endpoint_rejection |
| --- | --- | --- | --- | --- | --- | --- |
| baseline | 200 | 0 | 0 | 0 | 0 | 0 |
| endpoint_off | 200 | 163 | 5 | 0 | 163 | 163 |

Gap FP turnover, all cases:

| variant | new_false_positive_samples | removed_false_positive_samples |
| --- | --- | --- |
| baseline | 0 | 0 |
| endpoint_off | 117 | 0 |
| global_threshold_origin | 67 | 179 |
| candidate_distance_off | 383 | 405 |
| refinement_off | 4555 | 4217 |
| consistent_competition_energy | 37 | 74 |
| oracle_display | 0 | 0 |
| oracle_qrs | 0 | 0 |
| oracle_features | 0 | 0 |

[endpoint-ablation.csv](phase2/endpoint-ablation.csv) reports exact fixed distance bins, changes in FP/FN, recovery provenance, recovered full-versus-span filter-error quantiles and timing. [gaps-endpoint-recovery.json](phase2/gaps-endpoint-recovery.json) gives channel/symbol recovery and timing strata. Filter difference at a recovered extremum is not error against a validated anatomical landmark. Removing rejection does not repair edge transients or establish reliable timing.

Endpoint removal affects both new span endpoints and the original record edges. Its recoveries far from a **new** boundary occur at original record edges repeated across gap cases; they are not evidence of a nonlocal endpoint operation. Within the new <250 ms region, it recovers 163/200 references and leaves 37 missed, with five FP in the corresponding detection-distance region. The full-record control matched 190/200.

For these 163 recovered references, absolute timing error has median 2.777778 ms, p95 33.055556 ms and maximum 44.444444 ms. Absolute span-versus-full filtered difference at the recovered extremum has median 0.071285 mV, p95 1.030471 mV and maximum 2.466944 mV. All 163 point to candidates actually rejected by the frozen endpoint rule. See [new-endpoint-recovery.json](phase2/new-endpoint-recovery.json). Matching within 150 ms does not resolve the substantial waveform/context differences.

![Endpoint ablation by boundary distance](phase2/boundary-endpoint.png)

**5–6. Display-filter and detector-feature boundary findings.** The sequential controls are labelled **DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE**. First supply the known full-record display-filtered slice, then additionally the full detector-band slice, then additionally full gradient/squared-gradient/integrated-energy slices. Each replacement occurs at the actual pipeline stage, on unchanged eligible spans; downstream decisions remain local. The full context is intentionally unavailable in a real missing-data case and never enters a candidate.

Each row below compares with the preceding control (display against real baseline, QRS against display, features against QRS). FP/FN columns are absolute counts for that oracle. These conditional effects interact; their totals must not be interpreted as independent additive causal percentages.

All three oracle controls retain the endpoint guard. Zero recovered matches under that guard does not prove the filter is harmless after removing it: the guard can mask upstream effects. An oracle × endpoint-removal interaction was **not measured**, because it was outside the declared ablation matrix. No new combination was added after seeing these results.

| variant | oracle_stage_lost | oracle_stage_gained | oracle_stage_shifted | fp | fn |
| --- | --- | --- | --- | --- | --- |
| oracle_display | 0 | 0 | 11 | 4399 | 54832 |
| oracle_qrs | 0 | 0 | 0 | 4399 | 54832 |
| oracle_features | 0 | 0 | 0 | 4399 | 54832 |

Even after full display/QRS/features are supplied, local decisions lose **2120**, gain **1899**, and shift **0** matches relative to full-record detections rescored on exactly the same eligible spans. This residual includes threshold support/origin, candidate edge handling and competition, refinement support, endpoint and refined competition; it is not all attributed to one mechanism. See [filter-oracle-analysis.csv](phase2/filter-oracle-analysis.csv), [oracle-residual-analysis.json](phase2/oracle-residual-analysis.json), and all oracle metrics in [gap-ablation-pooled.csv](phase2/gap-ablation-pooled.csv). No alternative display filter was developed, and no universal guard band was established.

![Conditional oracle effects](phase2/oracle-stages.png)

**7. Threshold-origin findings.** Original-coordinate anchoring changes only the nominal 8-second block origin. A block intersecting a span is assigned only over observed samples in that span; its existing half-block support is clipped to the same span. No excluded sample, fill value or other span enters a statistic. All numeric constants remain frozen. At original offset zero, all 96 full-record peak/threshold arrays remain exactly identical.

Results at least 30 seconds from the new boundary, fixed distance sweep:

| variant | references | tp | fp | lost_matches | gained_matches | lost_vs_full_record | gained_vs_full_record | threshold_changed_at_reference | paired_shift_absolute_ms_p95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 621642 | 599211 | 1797 | 0 | 0 | 588 | 662 | 0 | 0 |
| global_threshold_origin | 621642 | 599137 | 1757 | 662 | 588 | 0 | 0 | 301337 | 0 |

The exact far-distance changes and unchanged upstream hashes isolate origin handling as a downstream cause, distinct from filter-transient magnitude. Clipped threshold statistics near a gap still differ from full-record statistics. Anchoring is therefore not a guarantee of complete boundary equivalence. See [threshold-origin-ablation.csv](phase2/threshold-origin-ablation.csv).

The strict >30-second check contains the same 621,642 eligible repeated-reference observations (none falls exactly on 30 seconds). Local restarting loses 588 full-record matches and gains 662 others; original-coordinate anchoring removes all **1,250 reference-match disagreements** and has zero matched timing shifts against full-record processing in this stratum. It changes the applied threshold at 301,337 references, loses 662 and gains 588 matches versus the span baseline, and therefore reduces TP by 74. [distant-origin-evidence.json](phase2/distant-origin-evidence.json) records exact integer-distance and round-trip-float checks. This is evidence of origin sensitivity, not a universally safe distance or an optimized guard band.

![Threshold origin by boundary distance](phase2/boundary-threshold-origin.png)

**8. Minimum-separation findings.** Only one baseline miss has all feasible opportunities removed by initial separation (record 223/channel 1). Across missed references there are 44,705 suppressed nearby opportunities; 773 exceed the diagnostic threshold array, covering 309 distinct missed references. That threshold was not actually evaluated for a removed candidate, so those 309 are not claimed causal recoveries. Suppressors, winner/loser energies, symbols and within-span reference spacing are retained in [separation-analysis.csv](phase2/separation-analysis.csv) and its detailed ignored event file.

Removing initial separation alone, while retaining the later refined-peak 250 ms competition, loses 52 and gains 49 full-record matches (channel 0: 3/3; channel 1: 49/46). FP changes +4/−52 by channel and 473 jointly matched timings shift. These interactions do not justify a new arbitrary refractory duration. No replacement duration was searched or introduced. The existing refined competition compares current candidate energy with the previous refined-location energy; the separate consistent-coordinate ablation compares the two entering-candidate energies using the same 250 ms rule. Full-record losses/gains are 6/10, with FP −3 overall and one timing shift.

**9. Refinement findings.** Seventy-seven baseline misses involve an in-tolerance candidate moved outside tolerance; 223 have both candidate and chosen extremum outside tolerance. Eighty entering candidates at missed references are moved outside tolerance when secondary paths are included. The actual search interval, median support, selected sign and displacement are retained. Removing refinement alone loses 145 and gains 135 baseline matches; FP increases by 210 and 188,271 jointly matched samples shift. Channel-0 absolute timing p95 worsens from 11.111111 to 25 ms; channel-1 p95 improves from 86.111111 to 52.777778 ms while its FN and FP both worsen. Improved conditional timing alone is not sufficient evidence for this change.

[refinement-analysis.csv](phase2/refinement-analysis.csv) contains missed-reference events; [baseline-feature-distributions.csv](phase2/baseline-feature-distributions.csv) includes matched and missed displacement, median and spacing distributions. [baseline-refinement-polarity.csv](phase2/baseline-refinement-polarity.csv) reports selected-extremum signs without inventing morphology. [refinement-median-boundary.json](phase2/refinement-median-boundary.json) compares actual near-boundary medians with full-context medians at the same candidate; this descriptive oracle comparison does not independently separate truncated support from waveform/filter effects. Whether an extremum is a larger non-QRS anatomical feature is **unresolved** from beat annotations alone. No landmark claim or window-width search is made.

**10. Record 104 and channel failures.** Channel 0/V5 retains TP=1,230/FP=2/FN=999: 998 misses stop below threshold; one is refinement outside tolerance. The first reference at sample 73 has candidate 4 refined to 17 (−56 samples = −155.555556 ms relative to the reference), then endpoint rejection. Endpoint removal adds an FP there and does not recover the reference under the frozen ±54-sample comparator. Channel 1 has 73 misses: 65 threshold, 2 endpoint, 3 refined competition and 3 refinement outside tolerance. No record-identity or annotation-class branch is used at inference.

[record104-analysis.json](phase2/record104-analysis.json) contains both channels, all symbol feature quantiles and the deterministic examples: first missed reference of each nonempty primary stage in original-time order, plus first matched control. Candidate-energy/threshold ratio divides by the actual finite positive threshold; invalid/absent denominators stay null with reasons. Suppressed-path threshold values are explicitly diagnostic. Detector-band amplitude is descriptive maximum absolute QRS-band amplitude in the existing ±100 ms radius, not a separate causal test.

For record 104/channel 0, the 864 missed `/` references have median candidate energy 0.0008473752, threshold 0.0010430958 and per-reference energy/threshold ratio 0.829239; the 516 matched `/` references have medians 0.0009159361, 0.0007618364 and 1.195926. Their median previous-reference spacings are 292 and 292.5 samples. The 133 missed `f` references have median ratio 0.760406, versus 4.312622 for 533 matched `f` references. These observed distributions quantify the threshold mismatch without deriving a class-specific cutoff or attributing anatomical identity. Medians of ratios are computed per reference, not by dividing the two marginal medians.

![Deterministic record 104 traces](phase2/record104-traces.png)

The six lowest-sensitivity baseline records within each stored channel remain visible below. All 48 records × 2 channels, including every previously weak record, remain in the development tables.

| record | channel | lead | tp | fp | fn | sensitivity | ppv |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 104 | 0 | V5 | 1230 | 2 | 999 | 0.551817 | 0.998377 |
| 114 | 0 | V5 | 1650 | 3 | 229 | 0.878127 | 0.998185 |
| 203 | 0 | MLII | 2701 | 11 | 279 | 0.906376 | 0.995944 |
| 208 | 0 | MLII | 2412 | 2 | 543 | 0.816244 | 0.999171 |
| 210 | 0 | MLII | 2548 | 2 | 102 | 0.961509 | 0.999216 |
| 228 | 0 | MLII | 1704 | 5 | 349 | 0.830005 | 0.997074 |
| 101 | 1 | V1 | 1566 | 644 | 299 | 0.839678 | 0.708597 |
| 106 | 1 | V1 | 1333 | 62 | 694 | 0.657622 | 0.955556 |
| 200 | 1 | V1 | 1747 | 114 | 854 | 0.671665 | 0.938743 |
| 201 | 1 | V1 | 1648 | 0 | 315 | 0.839531 | 1 |
| 208 | 1 | V1 | 1510 | 31 | 1445 | 0.510998 | 0.979883 |
| 221 | 1 | V1 | 1680 | 10 | 747 | 0.692213 | 0.994083 |

**11. Beat-symbol findings.** Primary-channel concentrations remain predominantly threshold failures. These annotation classes are evaluation strata, not diagnoses. All included symbols, including zero-support strata, are retained in candidate-symbol results; unmatched detections have no true symbol, so symbol-specific PPV is unavailable rather than fabricated.

| symbol | below_threshold | endpoint_rejection | matched | returned_outside_tolerance |
| --- | --- | --- | --- | --- |
| / | 864 | 0 | 6162 | 2 |
| V | 922 | 1 | 6206 | 1 |
| a | 84 | 0 | 66 | 0 |
| f | 134 | 0 | 848 | 0 |

![Failure stages by record and channel](phase2/failure-stage-record.png)

![Failure stages by reference symbol](phase2/failure-stage-symbol.png)

![Actual candidate energy and threshold](phase2/energy-threshold.png)

**12. Short spans.** Structural observation, numerical processability and scientific detection sufficiency stay separate. The 112 existing short-span cases cover seven lengths on 16 parent/channels. Lengths below 28 remain processing-unavailable; their observed references are not ordinary FN. At 360 Hz, the existing endpoint inequalities permit no integer peak for a span shorter than 180 samples; at exactly 180 only local sample 90 survives that condition. This mathematical feasibility bound is not a useful-context or reliability minimum. The same integer-feasibility property is tested at 250/360/500 Hz. No new minimum-span policy was added.

| variant | island_samples | cases | numerically_processable | observed_references | eligible_references | matched | returned_island_peaks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 1 | 16 | 0 | 16 | 0 | 0 | unavailable |
| endpoint_off | 1 | 16 | 0 | 16 | 0 | 0 | unavailable |
| baseline | 9 | 16 | 0 | 16 | 0 | 0 | unavailable |
| endpoint_off | 9 | 16 | 0 | 16 | 0 | 0 | unavailable |
| baseline | 15 | 16 | 0 | 16 | 0 | 0 | unavailable |
| endpoint_off | 15 | 16 | 0 | 16 | 0 | 0 | unavailable |
| baseline | 27 | 16 | 0 | 16 | 0 | 0 | unavailable |
| endpoint_off | 27 | 16 | 0 | 16 | 0 | 0 | unavailable |
| baseline | 28 | 16 | 16 | 16 | 16 | 0 | 0 |
| endpoint_off | 28 | 16 | 16 | 16 | 16 | 10 | 10 |
| baseline | 90 | 16 | 16 | 16 | 16 | 0 | 0 |
| endpoint_off | 90 | 16 | 16 | 16 | 16 | 16 | 16 |
| baseline | 180 | 16 | 16 | 16 | 16 | 6 | 6 |
| endpoint_off | 180 | 16 | 16 | 16 | 16 | 16 | 16 |

Actual primary stages within numerically processable baseline islands:

| island_samples | below_threshold | endpoint_rejection | matched |
| --- | --- | --- | --- |
| 28 | 6 | 10 | 0 |
| 90 | 0 | 16 | 0 |
| 180 | 0 | 10 | 6 |

Scientific minimum context remains **unresolved**, even where endpoint removal yields matches. [short-span-development.csv](phase2/short-span-development.csv) retains all variants, actual stage reasons and returned-peak counts. All 592 cases retain the original excluded and observed-unavailable accounting (142 excluded references; 64 unavailable observed references in 832 observed samples), unchanged across variants.

**13. Research candidate inventory.** Exactly 2 candidates were registered after the isolated results. [candidate-registry.json](phase2/candidate-registry.json) provides exact serialized configuration, source/function hashes, parameter provenance, rationale and risks. Candidate execution is confined to `research.priority2r.candidates`, accepts observed spans without record IDs or reference labels, and exposes no oracle option. All constants come from the frozen implementation; no new numerical parameter was fitted.

**R2R-C01 — Original-coordinate threshold anchoring** (`global_threshold_origin`).

The isolated origin change leaves full-record outputs exactly unchanged and measurably alters distant gap detections while all upstream arrays remain identical. It targets dependence on where a disconnected span begins, not aggregate score improvement.

Changed mechanism: Anchor existing 8-second threshold blocks to original sample zero; clip each assignment and existing half-block support to the current observed span

Risks: Partial blocks still have reduced support. All-gap TP decreases by 152 while FP decreases by 112; incidental gains from local restarts are lost. Global anchoring is not presumed correct or clinically reliable.

Unaddressed: Dominant fully observed threshold misses, endpoint rejection, filter transients, refinement and competition, short-span scientific sufficiency

**R2R-C02 — Consistent competition-energy coordinates** (`consistent_competition_energy`).

Trace evidence identifies unequal coordinates in the existing comparison. The isolated change uses the same already-computed energy signal and frozen 250 ms condition; no replacement duration or fitted threshold is introduced.

Changed mechanism: In existing refined-peak competition, compare current entering-candidate energy with previous entering-candidate energy, instead of previous refined-location energy

Risks: Full records lose 6 and gain 10 matches, with FP -3 overall. Record 105/channel 1 loses 3 and gains 1 with FP +3; record 209/channel 1 loses 1 with FP +1 and a timing shift. Gap gains are 37 repetitions of one parent/channel improvement, not 37 independent successes.

Unaddressed: Most threshold misses, endpoint losses, initial separation, filter boundaries, refinement anatomy and reliable short-span context


The rejected/undeveloped mechanisms and reasons remain explicit in the registry. Reusing an identical isolated-ablation result is declared, hashed and verified byte/configuration-equivalent; it is development evidence already examined, not a new unseen experiment. No combinations were searched and no final winner is designated.

**14. Exact candidate development metrics.** Baseline and candidate pooled full-record metrics, by stored channel:

| variant | channel | tp | fp | fn | sensitivity | ppv | f1 | lost_matches | gained_matches | shifted_matches |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 0 | 106419 | 63 | 3075 | 0.971916 | 0.999408 | 0.985471 | 0 | 0 | 0 |
| baseline | 1 | 103243 | 1287 | 6251 | 0.942910 | 0.987688 | 0.964780 | 0 | 0 | 0 |
| global_threshold_origin | 0 | 106419 | 63 | 3075 | 0.971916 | 0.999408 | 0.985471 | 0 | 0 | 0 |
| global_threshold_origin | 1 | 103243 | 1287 | 6251 | 0.942910 | 0.987688 | 0.964780 | 0 | 0 | 0 |
| consistent_competition_energy | 0 | 106420 | 62 | 3074 | 0.971925 | 0.999418 | 0.985480 | 0 | 1 | 0 |
| consistent_competition_energy | 1 | 103246 | 1285 | 6248 | 0.942938 | 0.987707 | 0.964803 | 6 | 9 | 1 |

All-gap descendant metrics, by stored channel (repeated parent/reference observations):

| variant | channel | references | tp | fp | fn | sensitivity | ppv | f1 | lost_matches | gained_matches | delta_fp | excluded_references | unavailable_observed_references |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 0 | 744411 | 720356 | 520 | 24055 | 0.967686 | 0.999279 | 0.983229 | 0 | 0 | 0 | 71 | 32 |
| baseline | 1 | 744411 | 713634 | 3879 | 30777 | 0.958656 | 0.994594 | 0.976294 | 0 | 0 | 0 | 71 | 32 |
| global_threshold_origin | 0 | 744411 | 720303 | 518 | 24108 | 0.967615 | 0.999281 | 0.983193 | 1111 | 1058 | -2 | 71 | 32 |
| global_threshold_origin | 1 | 744411 | 713535 | 3769 | 30876 | 0.958523 | 0.994746 | 0.976298 | 748 | 649 | -110 | 71 | 32 |
| consistent_competition_energy | 0 | 744411 | 720393 | 483 | 24018 | 0.967736 | 0.999330 | 0.983279 | 0 | 37 | -37 | 71 | 32 |
| consistent_competition_energy | 1 | 744411 | 713634 | 3879 | 30777 | 0.958656 | 0.994594 | 0.976294 | 0 | 0 | 0 | 71 | 32 |

Immediate boundary counts:

| variant | references | tp | fp | lost_matches | gained_matches |
| --- | --- | --- | --- | --- | --- |
| baseline | 200 | 0 | 0 | 0 | 0 |
| global_threshold_origin | 200 | 0 | 0 | 0 | 0 |
| consistent_competition_energy | 200 | 0 | 0 | 0 | 0 |

Machine precision values and explicit unavailable reasons are in [candidate-development-results.csv](phase2/candidate-development-results.csv), [candidate-gap-results.csv](phase2/candidate-gap-results.csv), [candidate-record-results.csv](phase2/candidate-record-results.csv), [candidate-symbol-results.csv](phase2/candidate-symbol-results.csv), and [candidate-boundary-results.csv](phase2/candidate-boundary-results.csv). Each comparison uses exactly the frozen eligible-reference sets, symbols, flutter exclusion, inclusive 150 ms one-to-one comparator, offset sign and record/channel identity. Reference-distance Se and detection-distance PPV have distinct denominators at bin edges; bin F1 stays unavailable for that reason. Exact per-reference sample distances remain in ignored compressed CSVs.

**15. Tradeoffs and timing.** All isolated controls remain visible, not just candidate configurations:

| variant | channel | tp | fp | fn | lost_matches | gained_matches | shifted_matches |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 0 | 106419 | 63 | 3075 | 0 | 0 | 0 |
| baseline | 1 | 103243 | 1287 | 6251 | 0 | 0 | 0 |
| endpoint_off | 0 | 106444 | 70 | 3050 | 0 | 25 | 0 |
| endpoint_off | 1 | 103269 | 1295 | 6225 | 0 | 26 | 0 |
| global_threshold_origin | 0 | 106419 | 63 | 3075 | 0 | 0 | 0 |
| global_threshold_origin | 1 | 103243 | 1287 | 6251 | 0 | 0 | 0 |
| candidate_distance_off | 0 | 106419 | 67 | 3075 | 3 | 3 | 123 |
| candidate_distance_off | 1 | 103240 | 1235 | 6254 | 49 | 46 | 350 |
| refinement_off | 0 | 106419 | 89 | 3075 | 4 | 4 | 92537 |
| refinement_off | 1 | 103233 | 1471 | 6261 | 141 | 131 | 95734 |
| consistent_competition_energy | 0 | 106420 | 62 | 3074 | 0 | 1 | 0 |
| consistent_competition_energy | 1 | 103246 | 1285 | 6248 | 6 | 9 | 1 |

| variant | channel | signed_offset_ms_p5 | signed_offset_ms_p50 | signed_offset_ms_p95 | absolute_offset_ms_p95 |
| --- | --- | --- | --- | --- | --- |
| baseline | 0 | -2.777778 | 0 | 5.555556 | 11.111111 |
| baseline | 1 | -25 | 2.777778 | 83.333333 | 86.111111 |
| endpoint_off | 0 | -2.777778 | 0 | 5.555556 | 11.111111 |
| endpoint_off | 1 | -25 | 2.777778 | 83.333333 | 86.111111 |
| global_threshold_origin | 0 | -2.777778 | 0 | 5.555556 | 11.111111 |
| global_threshold_origin | 1 | -25 | 2.777778 | 83.333333 | 86.111111 |
| candidate_distance_off | 0 | -2.777778 | 0 | 5.555556 | 11.111111 |
| candidate_distance_off | 1 | -25 | 2.777778 | 86.111111 | 86.111111 |
| refinement_off | 0 | -19.444444 | 2.777778 | 25 | 25 |
| refinement_off | 1 | -33.333333 | -2.777778 | 50 | 52.777778 |
| consistent_competition_energy | 0 | -2.777778 | 0 | 5.555556 | 11.111111 |
| consistent_competition_energy | 1 | -25 | 2.777778 | 83.333333 | 86.111111 |

Full-record FP turnover:

| variant | new_false_positive_samples | removed_false_positive_samples |
| --- | --- | --- |
| baseline | 0 | 0 |
| endpoint_off | 15 | 0 |
| global_threshold_origin | 0 | 0 |
| candidate_distance_off | 158 | 206 |
| refinement_off | 1498 | 1288 |
| consistent_competition_energy | 10 | 13 |

Actual full-record candidate suppression and competition event counts (events, not distinct reference beats):

| variant | candidate_suppression_events | endpoint_rejection_events | refined_competition_events |
| --- | --- | --- | --- |
| baseline | 2341327 | 67 | 231 |
| global_threshold_origin | 2341327 | 67 | 231 |
| consistent_competition_energy | 2341327 | 67 | 230 |

There is no weighted score or candidate ranking. Origin anchoring cannot repair the dominant fully observed threshold misses; consistent competition affects a small subset and can exchange lost/gained matches. Endpoint-off and refinement-off remain experiments with separate failure risks. NSTDB candidate robustness: **not measured** in this phase; its 24 frozen channels and two-parent development status were verified in Phase 1. No independent-population conclusion follows from these data.

Per-channel record means, minima and quartiles for sensitivity/PPV/F1 are retained in [full-ablation-record-distribution.csv](phase2/full-ablation-record-distribution.csv), separately from reference-pooled metrics. The figures below show every record and both stored channels.

![Paired candidate record tradeoffs](phase2/candidate-record-tradeoffs.png)

![Paired candidate boundary tradeoffs](phase2/candidate-boundary-tradeoffs.png)

![Timing-offset quantiles](phase2/timing-offset-quantiles.png)

**16. Files added/changed.** Additions are confined to `backend/research/priority2r/`, `backend/tests/test_priority2r*.py`, `docs/priority2r/`, and ignored `backend/research/results/priority2r/`. No shared production, Priority #1, quality, evaluator or frontend source edits were made. Large per-sample arrays/events stay ignored; compact manifests/tables and figures follow existing repository conventions. Every figure has underlying machine-readable values in [baseline-figure-data.json](phase2/baseline-figure-data.json) or [development-figure-data.json](phase2/development-figure-data.json). Source and output hashes are in [phase2-reproducibility.json](phase2/phase2-reproducibility.json) and [artifact-inventory.json](phase2/artifact-inventory.json).

**17. Tests and reconciliation.** Phase 2 full backend: **398 passed**, zero failures/errors/skips, including the unchanged 38 evaluator tests and new tracing/candidate/reporting fixtures. Tests cover exact trace/default equality, controlled primary stages, single mechanisms, partial global blocks, coordinates, span-only access, serialization, quarantine, oracle substitutions and separate bin denominators. Final backend Ruff and `git diff --check` pass. Phase 1 frontend typecheck/lint/build and 20 Playwright passes are carried forward because final hashes prove all frontend code/configuration unchanged; no redundant frontend rerun. Independent reconciliation rescores all **576 full-record** and **5,328 gap** variant results with the unchanged comparator, checks every reference/detection row and output checksum, exact eligible sets, original coordinates and clipped supports, unchanged upstream arrays and oracle slice identities. Exact command outputs are retained under `phase2/commands/` and ignored verification logs.

**18–19. Protected systems and production freeze.** Final [protected-hash-verification.json](phase2/protected-hash-verification.json) confirms all protected source/configuration files, seven model/metadata files, the evaluator, all 2,772 Priority #2 artifacts and the Phase 1 evidence remain unchanged. [phase2-verification.json](phase2/phase2-verification.json) records the complete verification. Original grid, gap positions, span/channel IDs, independent span processing, RR gap exclusions, parent-selection restriction, provenance separation, quality independence, history/report/assistant semantics and default qualified output remain frozen. A reference miss never changes sample validity. Candidates never bridge/concatenate spans or borrow opposite-gap context. There is no API/UI selector, production rollout, model recalibration or landmark implementation.

**20. Phase-2 decision.** **READY FOR CANDIDATE-LOCK PHASE**

Two narrow, scientifically coherent detector candidates address measured origin/competition mechanisms with frozen constants and explicit adverse strata. This permits designing Phase 3 without exploratory tuning for those mechanisms; it does not resolve the broader threshold/edge-reliability problems, select a winner, or authorize locking either candidate. Phase 3 may reject both.

This is an engineering-development readiness classification. The dominant baseline threshold weakness, physiological identity of selected extrema and scientifically sufficient boundary/short-span context remain unresolved as remediation questions. No claim of clinical reliability follows. Work stops here: no Phase 3 candidate lock, external independent validation, production promotion, diagnostic interpretation, landmark detection or Priority #3 work has been performed.

Reproduction order (backend virtual environment): `phase1 capture`, `phase1 verify`, `phase1 sentinels`, Phase 1 `gates`, then `plan`, `schema`, `baseline`, `activate`, `experiments full --workers 1`, `experiments gaps --workers 2`, `baseline_report`, `summarize full/gaps`, `mechanisms full/gaps/polarity/median`, candidate registration/comparison, `verify full/gaps/gates`, `figures`, `report`, `verify finalize`. Consult each module's CLI for exact stage names. Existing outputs are immutable; use a separately archived/new output location for a fresh reproduction rather than overwrite the frozen evidence. Runtime/evidence is tied to the recorded dependency versions and source SHA-256.

For a read-only raw-input replay, run `python -m research.priority2r.replay full 104-0 --variant baseline` or `python -m research.priority2r.replay gaps gap-0000 --variant global_threshold_origin` from the backend environment. The command rechecks all arrays, block metadata, peaks and frozen-comparator metrics against the saved case. [raw-replay-verification.json](phase2/raw-replay-verification.json) records six successful baseline/candidate/oracle examples on record 104 and the first/last gap cases. Numerically unavailable spans are handled by the separate frozen processability checks. The additional predeclared trace windows and raw point values are indexed in [gap-trace-examples.json](phase2/gap-trace-examples.json); the first endpoint example is honestly retained at an original record edge rather than replaced with a more favorable new-gap example.

Mechanics references: [SciPy find_peaks documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html) and [installed-version distance-selection source](https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/signal/_peak_finding_utils.pyx). No external ECG outcomes were used.
