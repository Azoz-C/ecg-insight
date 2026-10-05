# Priority #2R — Phase 3 controlled candidate-lock gate

Both registered candidates retain scientifically useful narrow mechanisms, but neither addresses enough of the failure that opened Priority #2R to become its single independent-validation candidate. All mandated replay, NSTDB development, causal-audit and regression checks are complete. Production remains frozen.

This report covers **Phase 3 only**. MIT-BIH, NSTDB and gap descendants remain **development/exposed**. No new annotated ECG database, Phase 4 evaluation, production promotion, new candidate or combination was used.

## 1. Input integrity and protocol

The input package passed exact verification twice before new candidate results (initial capture and resumed pre-protocol recheck), and again after analyses: **24,732 distinct files**, including 2,772 Priority #2 artifacts, 21,534 Phase 2 artifacts, 191 protected source/configuration files, seven model/metadata files, Phase 1 evidence, all candidate sources and frozen datasets. There were zero mismatches. Old evidence was neither regenerated nor overwritten. The documented pre-existing Priority #2 import reorder remains the sole historical exception; current production bytes match the Phase 1 freeze exactly.

HEAD remains `a35f2f7ed102bf5d90efcbab28d18cbc5d98b3db`. The worktree was already dirty with earlier Priority #1/#2/Step 8 work; its status is captured in [input verification](phase3-input-verification.json) and [final protected hashes](phase3-protected-hashes.json). Those changes were preserved. Environment/dependency versions match the freeze: Python 3.13.14, NumPy 2.5.3, SciPy 1.18.1, WFDB 4.3.1 and pandas 3.0.5 on Windows; complete runtime information is retained in the input artifact.

[phase3-lock-protocol.json](phase3-lock-protocol.json) was sealed before Phase 3 candidate analyses. Protocol SHA-256: `e2d3dee01d0f3f43e267c54d0fe17e223a35a933e633df1c5c9097b01e066b42`. Its eligible identities are exactly R2R-C01 and R2R-C02, with baseline as control. It forbids combinations, other ablations, tuning, new numeric acceptance thresholds and ranking by aggregate metrics. A candidate must pass all six gates; a lack of a defensible single candidate produces the return-to-development decision.

Evaluator SHA-256: `dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49`. Inclusion remains `N L R B A a J S V r F e j n E / f Q ?`, with unchanged flutter handling, inclusive 150 ms matching and detected-minus-reference timing. The two stored channels and repeated gap/noise derivatives are never independent patients. The allowlist rejects external record/database identities before reading data.

Candidate source hashes (unchanged from Phase 2):

| source | SHA-256 |
| --- | --- |
| backend/research/priority2r/trace.py | b121f99eeb7e9baafa00a3be40ab39e95dcbe492caf6e7b976f2310c322d0e5c |
| backend/research/priority2r/data.py | 54923dbc6235b18779b6d93609370175ba53c39e61e131db56b578817b0f2fe0 |
| backend/research/priority2r/case.py | 554f80a46c09243976dbf954b50dbe5775521983025495e7cffe83c6735e6592 |
| backend/research/priority2r/experiments.py | c51a813f9efa59a57fafed5297085e5634b57e440c4ca619ae9573e2b58c3a6e |
| backend/research/priority2r/candidates.py | d187e51ecb642930268f96f65bcb3e33728c25347994b855321e781c80673983 |

| candidate | configuration SHA-256 |
| --- | --- |
| R2R-C01 | 5905e04ab3142dfacda69daa5550230926c28665df16a3ce064b9125b93f20b1 |
| R2R-C02 | c4286dc60c61433c3bc4671332fcca7a0e8e27c6d93d6c230538b1146d6ef269 |

Data and interval hashes, exact constants, source configuration and allowed decisions are retained in the sealed protocol. [Raw replay verification from Phase 2](../phase2/raw-replay-verification.json), both complete prior reports and their machine-readable candidate/failure manifests were inspected before this gate.

## 2. Candidate replay

Raw-input replay passed for **all 96 MIT-BIH channels and all 592 gap cases**, for baseline/C01/C02: 1,376 candidate runs plus 688 controls. Each replay compared every saved intermediate-array hash, threshold block/support, final peak coordinate, score, eligible reference and one-to-one match/offset against Phase 2. Separate reconciliation also reproduced saved FP turnover. There were no discrepancies.

Each observed span was filtered independently. The same display-filtered span array was reused across frozen detector configurations; no opposite-gap value or oracle array entered candidate inference. Unprocessable observed spans were regenerated and checked separately. Execution manifests pin the Phase 3 replay/audit code; candidate sources were never changed. See [candidate replay](phase3-candidate-replay.json), [paired replay results](phase3-paired-replay-results.csv), and ignored `replay/full` / `replay/gaps` case evidence.

Full-record metrics by stored channel:

| candidate | ch | TP | FP | FN | Se | PPV | F1 | lost | gained | shifted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 0 | 106419 | 63 | 3075 | 0.971916 | 0.999408 | 0.985471 | 0 | 0 | 0 |
| baseline | 1 | 103243 | 1287 | 6251 | 0.94291 | 0.987688 | 0.96478 | 0 | 0 | 0 |
| R2R-C01 | 0 | 106419 | 63 | 3075 | 0.971916 | 0.999408 | 0.985471 | 0 | 0 | 0 |
| R2R-C01 | 1 | 103243 | 1287 | 6251 | 0.94291 | 0.987688 | 0.96478 | 0 | 0 | 0 |
| R2R-C02 | 0 | 106420 | 62 | 3074 | 0.971925 | 0.999418 | 0.98548 | 0 | 1 | 0 |
| R2R-C02 | 1 | 103246 | 1285 | 6248 | 0.942938 | 0.987707 | 0.964803 | 6 | 9 | 1 |

C01 is exactly identical on all full-record arrays, peaks, matching and timing. C02 reproduces 6 lost and 10 gained full-record matches, one timing shift, 10 newly false-positive samples and 13 removed false-positive samples. The net change alone conceals adverse cases, which are listed below.

![Paired full-record metrics](phase3-record-pairs.png)

## 3. NSTDB development robustness

All **24 frozen derivative channels** were evaluated: parents 118/119, channels 0/1, SNR +24/+18/+12/+6/0/−6 dB. Baseline waveform/peak arrays and every interval result reproduce Priority #2 exactly. C01 is exactly invariant on all 24 uninterrupted records; no change is expected when the original offset is zero, and none occurred.

Processing occurs over the uninterrupted derivative, once per frozen detector configuration. Scoring follows the original manifest: initial 300 seconds clean, then alternating 120-second noisy/interleaved-clean intervals clipped to the recording end. These intervals are reporting partitions, not new filtering boundaries. Pooled counts and timing offsets combine the **existing interval matches**, without rematching across interval boundaries. A deterministic tooling test explicitly rejects the optimistic result that cross-interval rematching could create.

There are **1,008 interval result rows**. Tables retain parent, channel, SNR, condition, support, TP/FP/FN, Se/PPV/F1, paired gains/losses, FP turnover and signed/absolute timing. Full machine-precision data: [interval results](phase3-nstdb-interval-results.csv), [parent/channel/SNR/condition results](phase3-nstdb-parent-channel.csv), [two-parent pooled results](phase3-nstdb-results.csv). Individual reference matches, eligible sets and FP samples remain in ignored `nstdb/*.json` evidence. Only two original parent records support these repeated conditions; no population-generalization inference or confidence interval is made. SNR is not a clinical quality label.

The following counts sum the repeated SNR/channel observations; they are descriptive, not independent patient totals:

| candidate | condition | TP | FP | FN | lost | gained | shifted | new FP | removed FP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R2R-C01 | initial_clean | 8235 | 0 | 21 | 0 | 0 | 0 | 0 | 0 |
| R2R-C01 | interleaved_clean | 20492 | 0 | 160 | 0 | 0 | 0 | 0 | 0 |
| R2R-C01 | noisy | 19538 | 4344 | 2734 | 0 | 0 | 0 | 0 | 0 |
| R2R-C02 | initial_clean | 8235 | 0 | 21 | 0 | 0 | 0 | 0 | 0 |
| R2R-C02 | interleaved_clean | 20492 | 0 | 160 | 0 | 0 | 0 | 0 | 0 |
| R2R-C02 | noisy | 19536 | 4346 | 2736 | 13 | 11 | 1 | 15 | 13 |
| baseline | initial_clean | 8235 | 0 | 21 | 0 | 0 | 0 | 0 | 0 |
| baseline | interleaved_clean | 20492 | 0 | 160 | 0 | 0 | 0 | 0 | 0 |
| baseline | noisy | 19538 | 4344 | 2734 | 0 | 0 | 0 | 0 | 0 |

C02 changes only noisy-interval results: **13 lost / 11 gained matches**, one jointly matched timing shift, **15 new / 13 removed FP samples**. Thus noisy TP changes 19,538→19,536, FP 4,344→4,346 and FN 2,734→2,736. Initial-clean and interleaved-clean results remain identical. This is a measured regression/tradeoff, not a newly invented acceptance threshold.

Every parent/channel/SNR stratum with a nonzero C02 paired change (all are noisy):

| parent | ch | SNR dB | TP | FP | FN | lost | gained | shifted | new FP | removed FP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 118 | 0 | -6 | 459 | 602 | 528 | 1 | 0 | 0 | 3 | 2 |
| 118 | 0 | 0 | 642 | 492 | 345 | 2 | 3 | 0 | 2 | 3 |
| 118 | 0 | 6 | 931 | 258 | 56 | 0 | 2 | 0 | 0 | 2 |
| 118 | 1 | -6 | 540 | 406 | 447 | 1 | 2 | 1 | 1 | 2 |
| 118 | 1 | 0 | 855 | 259 | 132 | 0 | 3 | 0 | 0 | 3 |
| 119 | 0 | -6 | 396 | 652 | 473 | 2 | 0 | 0 | 2 | 0 |
| 119 | 0 | 0 | 584 | 559 | 285 | 3 | 1 | 0 | 3 | 1 |
| 119 | 0 | 6 | 829 | 294 | 40 | 1 | 0 | 0 | 1 | 0 |
| 119 | 1 | -6 | 535 | 415 | 334 | 2 | 0 | 0 | 2 | 0 |
| 119 | 1 | 0 | 791 | 243 | 78 | 1 | 0 | 0 | 1 | 0 |

![NSTDB noisy metrics](phase3-nstdb-noisy.png)

![NSTDB initial-clean metrics](phase3-nstdb-initial_clean.png)

![NSTDB interleaved-clean metrics](phase3-nstdb-interleaved_clean.png)

![NSTDB gains and losses by parent/channel](phase3-nstdb-paired.png)

All 216 parent/channel/SNR/condition/candidate rows, including clean conditions, are provided in the appendix; all 1,008 interval rows remain in the linked CSV. Timing quantiles condition on matched references and do not summarize misses.

## 4. C01 mechanism and lockability

**What it fixes.** C01 removes local restart of the existing 8-second threshold grid. All nominal anchors lie on the original sample grid. Assignments and half-block statistical support are clipped to the same observed span, with the frozen median/98th-percentile/0.25 formula and epsilon floor. No excluded sample, fill value, other span or reference label enters the threshold.

The audit checked **156,096 blocks**, including **1,810** whose support differs from the original full-record support. When both original support coordinates and energy values are exactly equal to full-record processing, thresholds are exactly equal. All cases whose local and original grids should coincide are verified exactly; there are no unexplained out-of-scope changes.

Numerical support comparisons against the already exposed full-record energy are diagnostic audit data only:

| support_clipped_vs_full | blocks | threshold_exactly_equal_full | absolute_threshold_difference_p50 | absolute_threshold_difference_p95 | absolute_threshold_difference_max |
| --- | --- | --- | --- | --- | --- |
| False | 154286 | 44123 | 1.00831e-17 | 2.0383e-16 | 5.3888e-07 |
| True | 1810 | 0 | 2.67592e-05 | 0.000976151 | 0.00446267 |

Unclipped support can still contain small span-versus-full filter/feature differences. Exact equality is not assumed from distance, and no magnitude is declared scientifically negligible. Clipping and upstream context differences remain distinct from the coordinate-origin artifact. Detailed original/local support, thresholds and exact-equality flags are retained in `c01-block-audit.csv.gz`; [C01 mechanism](phase3-c01-mechanism.json) records the checks.

**Gap behavior.** All-gap comparisons below are repeated descendants, not independent observations:

| candidate | references | TP | FP | FN | lost | gained | shifted | delta_fp | lost_vs_full_record | gained_vs_full_record |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 1488822 | 1433990 | 4399 | 54832 | 0 | 0 | 0 | 0 | 2131 | 1899 |
| R2R-C01 | 1488822 | 1433838 | 4287 | 54984 | 1859 | 1707 | 0 | -112 | 434 | 50 |
| R2R-C02 | 1488822 | 1434027 | 4362 | 54795 | 0 | 37 | 0 | -37 | 2131 | 1936 |

C01 loses 1,859 and gains 1,707 baseline matches: net TP −152, FP −112. Against the frozen uninterrupted-record reference-match control, 434 losses and 50 gains remain across all gap descendants. That control is labelled as full-record matching; it is not an independent validation population. The fixed >30-second distance-sweep stratum reproduces the earlier removal of all 1,250 origin-dependent reference-match disagreements (588 losses and 662 gains against full-record processing), with zero remaining matched timing shifts there. This reduces span-baseline TP by 74 in that stratum rather than optimizing sensitivity. It does **not** imply a safe 30-second guard or equivalence near clipped support.

**Explicit C01 answers.** (1) The grid-origin artifact is removed as claimed. (2) All uninterrupted MIT-BIH outputs remain exactly identical. (3) Clipped support, feature context and other detector stages leave gap disagreements. (4) Immediate-boundary matching remains 0/200. (5–6) Uninterrupted NSTDB is exactly unchanged, as expected. (7–8) Dominant full-record misses and record 104/channel 0 remain unchanged. (9) C01 is a narrow coordinate-invariance component, insufficient as the sole Priority #2R remediation.

## 5. C02 mechanism and lockability

**What it fixes.** The original comparison uses current entering-candidate energy against energy at the previous **refined** position. C02 instead compares both entering-candidate energies while keeping the existing 250 ms condition. The inconsistency is real and reproduced with the frozen Phase 2 synthetic decision fixture and every relevant actual trace. Energy, thresholds, candidate selection, refinement inputs/median/extrema and endpoint logic remain unchanged.

Every observed refinement/competition step was checked against its actual preceding survivor state. Direct coordinate-comparison changes are separated from propagated survivor-state changes and later survival effects:

| population | audited_refinements | direct_energy_coordinate_comparison | changed_decisions | propagated_previous_survivor | removed_final_samples | added_final_samples |
| --- | --- | --- | --- | --- | --- | --- |
| full | 211684 | 31 | 32 | 31 | 30 | 31 |
| gaps | 1439878 | 74 | 74 | 74 | 74 | 74 |
| nstdb | 52981 | 27 | 27 | 27 | 27 | 27 |

These are event counts, not reference-beat recoveries. Every changed final sample is accounted for by changed candidate survival. All changed events retain current/previous candidate coordinates, previous refined location, all relevant energies, spacing, both winners, final survival and reference-match consequences. NSTDB records both uninterrupted and interval-restricted consequences explicitly. There were **zero unexplained changes**. Complete evidence: [C02 mechanism](phase3-c02-mechanism.json), ignored `c02-all-changed-events.json` and `c02-changed-final-samples.csv.gz`.

Full-record adverse cases, including losses concealed by compensating gains:

| record | ch | TP | FP | FN | lost | gained | shifted | new FP | removed FP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 103 | 1 | 1911 | 105 | 173 | 1 | 1 | 0 | 1 | 1 |
| 105 | 1 | 2327 | 87 | 245 | 3 | 1 | 0 | 4 | 1 |
| 200 | 1 | 1748 | 113 | 853 | 1 | 2 | 0 | 2 | 3 |
| 209 | 1 | 2828 | 52 | 177 | 1 | 0 | 1 | 1 | 0 |

Record 105/channel 1 loses three and gains one match, with four new and one removed FP sample (net +3 FP). Record 209/channel 1 loses one match, adds one FP and shifts one jointly matched detection. Records 103/channel 1 and 200/channel 1 also lose matches despite compensating gains. These changes follow the same competition mechanism; anatomical superiority of one chosen extremum is not established by beat annotations.

**Explicit C02 answers.** (1–3) The inconsistency is real; C02 corrects exactly that coordinate comparison, and every effect has lineage. (4) Full records lose 6/gain 10 matches. (5) Adverse cases are shown above. (6) Gap cases gain 37 matches with FP −37, repeating one parent/channel improvement rather than 37 independent successes. (7) NSTDB noisy intervals lose 13/gain 11 with FP +2, while clean intervals are unchanged. (8) All 8,920 below-threshold misses remain. (9) Immediate-boundary matching remains 0/200. (10) This narrow consistency change is insufficient as the single Priority #2R validation candidate.

## 6. Dominant unresolved failure

This table prevents small aggregate movements from obscuring the detector problem. It is not a candidate ranking.

| candidate | fully_observed_fn | below_threshold_fn | record104_channel0_fn | record104_channel0_below_threshold_fn | primary_V_fn | primary_/_fn | primary_f_fn | primary_a_fn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 9326 | 8920 | 999 | 998 | 924 | 866 | 134 | 84 |
| R2R-C01 | 9326 | 8920 | 999 | 998 | 924 | 866 | 134 | 84 |
| R2R-C02 | 9322 | 8920 | 999 | 998 | 924 | 866 | 134 | 84 |

Primary-channel supports are V=7,130, `/`=7,028, `f`=982 and `a`=150. Their miss counts remain 924/866/134/84 under both candidates. Record 104/channel 0 still has 2,229 eligible references, TP=1,230, FP=2, FN=999, including 998 threshold misses. Both candidates leave **all 8,920** fully observed below-threshold misses untouched. Annotation symbols are evaluation strata, not diagnoses or runtime inputs.

![Remaining failure composition](phase3-dominant-failure.png)

## 7. Immediate boundary failure

| candidate | references | TP | FP | FN | lost | gained | shifted | timing_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 200 | 0 | 0 | 200 | 0 | 0 | 0 | unavailable |
| R2R-C01 | 200 | 0 | 0 | 200 | 0 | 0 | 0 | unavailable |
| R2R-C02 | 200 | 0 | 0 | 200 | 0 | 0 | 0 | unavailable |

All three rows retain **0/200 matched references**, compared with 190/200 in the original full-record control. Timing is unavailable because no reference in this region is matched. FP=0 is not evidence of successful detection. The prediction-distance bins contain two detections matched to references outside the reference-distance region; the full table therefore keeps reference and detection denominators separate and leaves binwise F1 unavailable.

Historical context only: **NON-CANDIDATE PHASE-2 ABLATION** `endpoint_off` recovered 163/200 and added five FP in the immediate prediction-distance region. It was not evaluated as a lock option or rerun here. Filter/context differences remain; there is no inferred safe guard band, reliable endpoint policy or validated anatomical R landmark.

![Boundary behavior](phase3-gap-boundary.png)

## 8. Short spans

| candidate | island_samples | cases | structurally_observed_cases | numerically_processable_cases | eligible_references | matched | returned_island_peaks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R2R-C01 | 1 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C01 | 9 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C01 | 15 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C01 | 27 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C01 | 28 | 16 | 16 | 16 | 16 | 0 | 0 |
| R2R-C01 | 90 | 16 | 16 | 16 | 16 | 0 | 0 |
| R2R-C01 | 180 | 16 | 16 | 16 | 16 | 6 | 6 |
| R2R-C02 | 1 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C02 | 9 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C02 | 15 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C02 | 27 | 16 | 16 | 0 | 0 | 0 | unavailable |
| R2R-C02 | 28 | 16 | 16 | 16 | 16 | 0 | 0 |
| R2R-C02 | 90 | 16 | 16 | 16 | 16 | 0 | 0 |
| R2R-C02 | 180 | 16 | 16 | 16 | 16 | 6 | 6 |
| baseline | 1 | 16 | 16 | 0 | 0 | 0 | unavailable |
| baseline | 9 | 16 | 16 | 0 | 0 | 0 | unavailable |
| baseline | 15 | 16 | 16 | 0 | 0 | 0 | unavailable |
| baseline | 27 | 16 | 16 | 0 | 0 | 0 | unavailable |
| baseline | 28 | 16 | 16 | 16 | 16 | 0 | 0 |
| baseline | 90 | 16 | 16 | 16 | 16 | 0 | 0 |
| baseline | 180 | 16 | 16 | 16 | 16 | 6 | 6 |

All 112 island cases reproduce structural observation and processability. Exact original peak arrays inside every island are equal for baseline/C01/C02, as checked in [short-span peak equality](phase3-short-span-peak-equality.json); equality is stronger than unchanged counts. Lengths 1/9/15/27 remain observed but numerically unavailable. At 28/90 samples, filtering is possible but no peaks survive; at 180 samples, six of 16 references are matched. The existing endpoint inequalities allow no integer peak below 180 samples at 360 Hz and only local sample 90 at exactly 180. This is algorithmic feasibility, not scientific sufficiency. **28 samples is not a reliable minimum.** Sufficient context remains **unresolved**; no minimum-span policy was added.

## 9. Candidate gates

| candidate | gate | status | explanation |
| --- | --- | --- | --- |
| R2R-C01 | A | PASS | Registered Phase 2 source/config hashes unchanged; all 96 full and 592 gap raw replays exactly reproduce arrays, peaks, matching and timing. No new parameter, annotation input or variant. |
| R2R-C01 | B | PASS | Observed spans filtered independently with gaps retained; original coordinates/span identities and unavailable accounting reproduced. All Priority #1 production sources and regressions remain frozen; no RR, selection, coverage, validity or quality policy change. |
| R2R-C01 | C | PASS | Frozen evaluator source/inclusion hashes, 150 ms inclusive matching, flutter exclusions and denominators preserved. All candidate replays and NSTDB baseline interval results agree exactly. |
| R2R-C01 | D | PASS | Every global threshold block and clipped support follows the declared original-coordinate formula, with unchanged upstream arrays and exact zero-origin invariance. |
| R2R-C01 | E | UNRESOLVED | All development strata and regressions are explicit and mechanistically interpretable. Gap anchoring loses 1,859 baseline matches and gains 1,707 while reducing FP by 112; uninterrupted MIT-BIH/NSTDB outputs stay unchanged. These tradeoffs have no established acceptability criterion, so no post-result tolerance is invented. |
| R2R-C01 | F | FAIL | C01 fixes the threshold-block coordinate origin but leaves all fully observed outputs, record 104/channel 0, and the 0/200 immediate-boundary result unchanged. It establishes neither boundary-safe detection nor sufficient short-span context; it is too narrow to be THE Priority #2R remediation. |
| R2R-C02 | A | PASS | Registered Phase 2 source/config hashes unchanged; all 96 full and 592 gap raw replays exactly reproduce arrays, peaks, matching and timing. No new parameter, annotation input or variant. |
| R2R-C02 | B | PASS | Observed spans filtered independently with gaps retained; original coordinates/span identities and unavailable accounting reproduced. All Priority #1 production sources and regressions remain frozen; no RR, selection, coverage, validity or quality policy change. |
| R2R-C02 | C | PASS | Frozen evaluator source/inclusion hashes, 150 ms inclusive matching, flutter exclusions and denominators preserved. All candidate replays and NSTDB baseline interval results agree exactly. |
| R2R-C02 | D | PASS | Every refinement/competition step checked using actual energies and preceding survivors. All changed decisions and final samples trace to direct energy-coordinate divergences or their downstream survivor-state effects; no unexplained change. |
| R2R-C02 | E | UNRESOLVED | Full-record losses (6) and gains (10), adverse record/channel cases, repeated gap outcomes, and every noisy/clean NSTDB stratum are retained with causal lineage. Some comparisons exchange missed references and false detections. An overall acceptable tradeoff is not established; no score or degradation tolerance is invented. |
| R2R-C02 | F | FAIL | C02 corrects a real competition inconsistency, but fully observed FN remain 9322, including 8920 below-threshold misses. Record 104/channel 0 retains 999 FN (998 threshold) and immediate-boundary matching remains 0/200. Its narrow effect does not remediate the dominant failure or establish boundary/short-span reliability. |

PASS/FAIL/UNRESOLVED are categorical conclusions, not a score. Integrity and causal coherence pass. Tradeoff acceptability remains unresolved without inventing post-result tolerances. Scope sufficiency fails for both candidates under the already declared purpose of Priority #2R. The small NSTDB aggregate regression is documented; the decision is not selected by whichever aggregate metric is largest.

## 10. Regression and testing

Full backend: **424 passed**, zero failures/errors/skips; 5 warnings retained in the log. Explicit frozen evaluator suite: **38 passed**. Explicit Priority #2R/Phase 3 suite: **83 passed**. The latter two suites are subsets of the full backend total, not additional independent tests. Phase 3 adds 26 deterministic tests covering identity/config/source restrictions, quarantine, unchanged inclusion/schedule/input files, adapter equality, C01 invariance, C02 lineage and corruption detection, frozen replay completion, interval-preserving pooling, no arbitrary tiebreak, deterministic lock payloads and the no-lock artifact path.

Backend Ruff and `git diff --check` pass. All 24,732 protected/input hashes pass at completion. Frontend source/configuration bytes remain unchanged, so the frozen Phase 1 typecheck/lint/build and 20 passing Playwright tests are carried forward as permitted; frontend tests were not redundantly rerun. No test or numerical tolerance was weakened. Exact commands, logs, JUnit counts and hashes are in [regression gates](phase3-regression-gates.json), `commands/`, and ignored verification storage.

The initial tooling-only smoke test passed 22 tests with one result-dependent test deselected before replay. The completed full suite includes all 26 Phase 3 tests, without skips/deselection. Assertions additionally verified every case's actual traces and all 1,008 NSTDB interval results. All seven figures were reviewed with their underlying CSV data retained in [figure data manifest](phase3-figure-data.json).

## 11. Files added and changed

Research additions are confined to `backend/research/priority2r_phase3/`: `__init__.py`, `assess.py`, `audits.py`, `common.py`, `context_checks.py`, `decision.py`, `figures.py`, `integrity.py`, `nstdb.py`, `protocol.py`, `replay.py`, `report.py`, `summarize.py`, `verify.py`. Tests: `backend/tests/test_priority2r_phase3.py`. Documents, tables, plots and manifests: `docs/priority2r/phase3/`. Larger replay traces and command logs: ignored `backend/research/results/priority2r/phase3/`.

There are **no shared production/API/UI/report/persistence/assistant/validity/quality/evaluator edits**, and no edits to the Phase 1/2 research files or prior reports. Prior working-tree changes are preserved. The new Phase 3 report is a research artifact, not a product-report change. [Reproducibility](phase3-reproducibility.json) records final tooling hashes; [artifact inventory](artifact-inventory.json) seals the output package.

## 12. Protected systems and data roles

Production detector/filter, Priority #1 original grid/validity/provenance/selection/RR rules, quality models, coefficients, labels, SQIs, quality gating, dataset splits and assistant configuration remain unchanged. No missed reference was relabelled as an invalid sample. No span was concatenated or bridged. Candidate inference has no annotation or record-identity argument. Future independent annotated datasets remain quarantined and untouched. See [protected hash verification](phase3-protected-hashes.json) and [final phase verification](phase3-verification.json).

## 13. Final decision

**LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT**

C01 is a coherent original-coordinate grid improvement and C02 corrects a real energy-coordinate inconsistency. Neither resolves the dominant threshold failure, record 104/channel 0, the immediate endpoint blind region, or scientifically sufficient boundary/short-span context. Selecting either as THE remediation would advance to validation without addressing enough of the problem. Their regressions are visible and traced, but no arbitrary acceptability threshold is introduced to force a lock.

[phase3-return-to-development.json](phase3-return-to-development.json) preserves both narrow mechanisms as possible future components and identifies hypothesis categories: dominant threshold-generation weakness, boundary-safe decisions with real filter/feature context, clipped threshold support, and scientifically sufficient short-span context. These are categories for separately authorized development, not implemented changes or numeric prescriptions.

No locked-candidate artifacts were created. No new candidate, C01+C02 combination, threshold/filter/endpoint redesign, ML work, independent validation, production rollout or Priority #3 work was performed. Phase 3 stops here.

## Reproduction and retained evidence

Use the recorded backend environment. Module order is `integrity`, resumed `integrity --recheck`, `protocol`, `replay full --workers 2`, `replay gaps --workers 2`, `nstdb`, `summarize`, `context_checks`, `figures`, `verify gates`, `integrity --final`, `assess`, `report`, then `verify finalize`. Invoke modules as `python -m research.priority2r_phase3.<module>`. Candidate sources/configurations and the evaluator are the Phase 2 frozen versions; no reconstructed detector copy is substituted.

All prior evidence and raw analysis outputs remain immutable; reporting outputs are sealed with the final inventory. Replay can resume completed cases only under the same source/protocol seal. A fresh repetition requires a separate archived output/workspace copy; do not overwrite these results or reinterpret development data as unseen validation. The protocol/start manifests preserve chronology, and every scientific figure names hashed underlying data. Full raw replay/audit evidence is local and ignored by Git, not an external dataset upload.

## Appendix — NSTDB parent/channel/SNR/condition results

Sensitivity/PPV/F1 are displayed to six significant digits; CSVs retain machine precision and explicit unavailable reasons. Rows repeat two source parents and their references across SNR conditions/channels. Clean conditions are reported separately, with no cross-interval rematching. Signed timing is detected minus reference; absolute p95 conditions on matched references.

### Noisy intervals

| candidate | parent | ch | SNR dB | TP | FP | FN | Se | PPV | F1 | lost | gained | new FP | removed FP | shifted | signed median ms | absolute p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R2R-C01 | 118 | 0 | -6 | 460 | 601 | 527 | 0.466059 | 0.433553 | 0.449219 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 141.806 |
| R2R-C02 | 118 | 0 | -6 | 459 | 602 | 528 | 0.465046 | 0.432611 | 0.448242 | 1 | 0 | 3 | 2 | 0 | 2.77778 | 141.944 |
| baseline | 118 | 0 | -6 | 460 | 601 | 527 | 0.466059 | 0.433553 | 0.449219 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 141.806 |
| R2R-C01 | 118 | 0 | 0 | 641 | 493 | 346 | 0.649443 | 0.565256 | 0.604432 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 133.333 |
| R2R-C02 | 118 | 0 | 0 | 642 | 492 | 345 | 0.650456 | 0.566138 | 0.605375 | 2 | 3 | 2 | 3 | 0 | 5.55556 | 133.333 |
| baseline | 118 | 0 | 0 | 641 | 493 | 346 | 0.649443 | 0.565256 | 0.604432 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 133.333 |
| R2R-C01 | 118 | 0 | 6 | 929 | 260 | 58 | 0.941236 | 0.781329 | 0.85386 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 102.778 |
| R2R-C02 | 118 | 0 | 6 | 931 | 258 | 56 | 0.943262 | 0.783011 | 0.855699 | 0 | 2 | 0 | 2 | 0 | 5.55556 | 102.778 |
| baseline | 118 | 0 | 6 | 929 | 260 | 58 | 0.941236 | 0.781329 | 0.85386 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 102.778 |
| R2R-C01 | 118 | 0 | 12 | 986 | 39 | 1 | 0.998987 | 0.961951 | 0.980119 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 58.3333 |
| R2R-C02 | 118 | 0 | 12 | 986 | 39 | 1 | 0.998987 | 0.961951 | 0.980119 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 58.3333 |
| baseline | 118 | 0 | 12 | 986 | 39 | 1 | 0.998987 | 0.961951 | 0.980119 | 0 | 0 | 0 | 0 | 0 | 5.55556 | 58.3333 |
| R2R-C01 | 118 | 0 | 18 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 52.7778 |
| R2R-C02 | 118 | 0 | 18 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 52.7778 |
| baseline | 118 | 0 | 18 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 52.7778 |
| R2R-C01 | 118 | 0 | 24 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 50 |
| R2R-C02 | 118 | 0 | 24 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 50 |
| baseline | 118 | 0 | 24 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 50 |
| R2R-C01 | 118 | 1 | -6 | 539 | 407 | 448 | 0.546099 | 0.569767 | 0.557682 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 133.611 |
| R2R-C02 | 118 | 1 | -6 | 540 | 406 | 447 | 0.547112 | 0.570825 | 0.558717 | 1 | 2 | 1 | 2 | 1 | 8.33333 | 133.472 |
| baseline | 118 | 1 | -6 | 539 | 407 | 448 | 0.546099 | 0.569767 | 0.557682 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 133.611 |
| R2R-C01 | 118 | 1 | 0 | 852 | 262 | 135 | 0.863222 | 0.764811 | 0.811042 | 0 | 0 | 0 | 0 | 0 | -8.33333 | 91.6667 |
| R2R-C02 | 118 | 1 | 0 | 855 | 259 | 132 | 0.866261 | 0.767504 | 0.813898 | 0 | 3 | 0 | 3 | 0 | -8.33333 | 92.5 |
| baseline | 118 | 1 | 0 | 852 | 262 | 135 | 0.863222 | 0.764811 | 0.811042 | 0 | 0 | 0 | 0 | 0 | -8.33333 | 91.6667 |
| R2R-C01 | 118 | 1 | 6 | 982 | 63 | 5 | 0.994934 | 0.939713 | 0.966535 | 0 | 0 | 0 | 0 | 0 | -8.33333 | 22.2222 |
| R2R-C02 | 118 | 1 | 6 | 982 | 63 | 5 | 0.994934 | 0.939713 | 0.966535 | 0 | 0 | 0 | 0 | 0 | -8.33333 | 22.2222 |
| baseline | 118 | 1 | 6 | 982 | 63 | 5 | 0.994934 | 0.939713 | 0.966535 | 0 | 0 | 0 | 0 | 0 | -8.33333 | 22.2222 |
| R2R-C01 | 118 | 1 | 12 | 987 | 1 | 0 | 1 | 0.998988 | 0.999494 | 0 | 0 | 0 | 0 | 0 | -11.1111 | 22.2222 |
| R2R-C02 | 118 | 1 | 12 | 987 | 1 | 0 | 1 | 0.998988 | 0.999494 | 0 | 0 | 0 | 0 | 0 | -11.1111 | 22.2222 |
| baseline | 118 | 1 | 12 | 987 | 1 | 0 | 1 | 0.998988 | 0.999494 | 0 | 0 | 0 | 0 | 0 | -11.1111 | 22.2222 |
| R2R-C01 | 118 | 1 | 18 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 18 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 18 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 24 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 24 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 24 | 987 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 119 | 0 | -6 | 398 | 650 | 471 | 0.457998 | 0.379771 | 0.415232 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 141.667 |
| R2R-C02 | 119 | 0 | -6 | 396 | 652 | 473 | 0.455696 | 0.377863 | 0.413146 | 2 | 0 | 2 | 0 | 0 | 2.77778 | 141.667 |
| baseline | 119 | 0 | -6 | 398 | 650 | 471 | 0.457998 | 0.379771 | 0.415232 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 141.667 |
| R2R-C01 | 119 | 0 | 0 | 586 | 557 | 283 | 0.674338 | 0.512686 | 0.582505 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 135.417 |
| R2R-C02 | 119 | 0 | 0 | 584 | 559 | 285 | 0.672037 | 0.510936 | 0.580517 | 3 | 1 | 3 | 1 | 0 | 2.77778 | 135.694 |
| baseline | 119 | 0 | 0 | 586 | 557 | 283 | 0.674338 | 0.512686 | 0.582505 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 135.417 |
| R2R-C01 | 119 | 0 | 6 | 830 | 293 | 39 | 0.955121 | 0.739092 | 0.833333 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 62.6389 |
| R2R-C02 | 119 | 0 | 6 | 829 | 294 | 40 | 0.95397 | 0.738201 | 0.832329 | 1 | 0 | 1 | 0 | 0 | 2.77778 | 62.7778 |
| baseline | 119 | 0 | 6 | 830 | 293 | 39 | 0.955121 | 0.739092 | 0.833333 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 62.6389 |
| R2R-C01 | 119 | 0 | 12 | 868 | 39 | 1 | 0.998849 | 0.957001 | 0.977477 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 12 | 868 | 39 | 1 | 0.998849 | 0.957001 | 0.977477 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 12 | 868 | 39 | 1 | 0.998849 | 0.957001 | 0.977477 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 18 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 18 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 18 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 24 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 24 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 24 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 1 | -6 | 537 | 413 | 332 | 0.617952 | 0.565263 | 0.590434 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 131.111 |
| R2R-C02 | 119 | 1 | -6 | 535 | 415 | 334 | 0.61565 | 0.563158 | 0.588235 | 2 | 0 | 2 | 0 | 0 | 8.33333 | 131.389 |
| baseline | 119 | 1 | -6 | 537 | 413 | 332 | 0.617952 | 0.565263 | 0.590434 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 131.111 |
| R2R-C01 | 119 | 1 | 0 | 792 | 242 | 77 | 0.911392 | 0.765957 | 0.83237 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 40.1389 |
| R2R-C02 | 119 | 1 | 0 | 791 | 243 | 78 | 0.910242 | 0.76499 | 0.831319 | 1 | 0 | 1 | 0 | 0 | 11.1111 | 40.2778 |
| baseline | 119 | 1 | 0 | 792 | 242 | 77 | 0.911392 | 0.765957 | 0.83237 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 40.1389 |
| R2R-C01 | 119 | 1 | 6 | 860 | 24 | 9 | 0.989643 | 0.972851 | 0.981175 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 6 | 860 | 24 | 9 | 0.989643 | 0.972851 | 0.981175 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 6 | 860 | 24 | 9 | 0.989643 | 0.972851 | 0.981175 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 12 | 867 | 0 | 2 | 0.997699 | 1 | 0.998848 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 12 | 867 | 0 | 2 | 0.997699 | 1 | 0.998848 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 12 | 867 | 0 | 2 | 0.997699 | 1 | 0.998848 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 18 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 12.7778 |
| R2R-C02 | 119 | 1 | 18 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 12.7778 |
| baseline | 119 | 1 | 18 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 12.7778 |
| R2R-C01 | 119 | 1 | 24 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 11.1111 |
| R2R-C02 | 119 | 1 | 24 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 11.1111 |
| baseline | 119 | 1 | 24 | 869 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 11.1111 |

### Initial Clean intervals

| candidate | parent | ch | SNR dB | TP | FP | FN | Se | PPV | F1 | lost | gained | new FP | removed FP | shifted | signed median ms | absolute p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R2R-C01 | 118 | 0 | -6 | 356 | 0 | 6 | 0.983425 | 1 | 0.991643 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 31.25 |
| R2R-C02 | 118 | 0 | -6 | 356 | 0 | 6 | 0.983425 | 1 | 0.991643 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 31.25 |
| baseline | 118 | 0 | -6 | 356 | 0 | 6 | 0.983425 | 1 | 0.991643 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 31.25 |
| R2R-C01 | 118 | 0 | 0 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C02 | 118 | 0 | 0 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| baseline | 118 | 0 | 0 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C01 | 118 | 0 | 6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C02 | 118 | 0 | 6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| baseline | 118 | 0 | 6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C01 | 118 | 0 | 12 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C02 | 118 | 0 | 12 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| baseline | 118 | 0 | 12 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C01 | 118 | 0 | 18 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C02 | 118 | 0 | 18 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| baseline | 118 | 0 | 18 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C01 | 118 | 0 | 24 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C02 | 118 | 0 | 24 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| baseline | 118 | 0 | 24 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 30.5556 |
| R2R-C01 | 118 | 1 | -6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | -6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | -6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 0 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 0 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 0 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 6 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 12 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 12 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 12 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 18 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 18 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 18 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 24 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 24 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 24 | 361 | 0 | 1 | 0.997238 | 1 | 0.998617 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 119 | 0 | -6 | 322 | 0 | 4 | 0.98773 | 1 | 0.993827 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | -6 | 322 | 0 | 4 | 0.98773 | 1 | 0.993827 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | -6 | 322 | 0 | 4 | 0.98773 | 1 | 0.993827 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 0 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 0 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 0 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 12 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 12 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 12 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 18 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 18 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 18 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 24 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 24 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 24 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 1 | -6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | -6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | -6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 0 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 0 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 0 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 6 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 12 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 12 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 12 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 18 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 18 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 18 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C01 | 119 | 1 | 24 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| R2R-C02 | 119 | 1 | 24 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |
| baseline | 119 | 1 | 24 | 326 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 11.1111 | 13.8889 |

### Interleaved Clean intervals

| candidate | parent | ch | SNR dB | TP | FP | FN | Se | PPV | F1 | lost | gained | new FP | removed FP | shifted | signed median ms | absolute p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R2R-C01 | 118 | 0 | -6 | 883 | 0 | 46 | 0.950484 | 1 | 0.974614 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C02 | 118 | 0 | -6 | 883 | 0 | 46 | 0.950484 | 1 | 0.974614 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| baseline | 118 | 0 | -6 | 883 | 0 | 46 | 0.950484 | 1 | 0.974614 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C01 | 118 | 0 | 0 | 920 | 0 | 9 | 0.990312 | 1 | 0.995133 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C02 | 118 | 0 | 0 | 920 | 0 | 9 | 0.990312 | 1 | 0.995133 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| baseline | 118 | 0 | 0 | 920 | 0 | 9 | 0.990312 | 1 | 0.995133 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C01 | 118 | 0 | 6 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C02 | 118 | 0 | 6 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| baseline | 118 | 0 | 6 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C01 | 118 | 0 | 12 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C02 | 118 | 0 | 12 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| baseline | 118 | 0 | 12 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C01 | 118 | 0 | 18 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C02 | 118 | 0 | 18 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| baseline | 118 | 0 | 18 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C01 | 118 | 0 | 24 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C02 | 118 | 0 | 24 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| baseline | 118 | 0 | 24 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 47.2222 |
| R2R-C01 | 118 | 1 | -6 | 901 | 0 | 28 | 0.96986 | 1 | 0.984699 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | -6 | 901 | 0 | 28 | 0.96986 | 1 | 0.984699 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | -6 | 901 | 0 | 28 | 0.96986 | 1 | 0.984699 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 0 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 0 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 0 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 6 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 6 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 6 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 12 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 12 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 12 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 18 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 18 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 18 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 118 | 1 | 24 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C02 | 118 | 1 | 24 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| baseline | 118 | 1 | 24 | 929 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | -13.8889 | 22.2222 |
| R2R-C01 | 119 | 0 | -6 | 747 | 0 | 45 | 0.943182 | 1 | 0.97076 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | -6 | 747 | 0 | 45 | 0.943182 | 1 | 0.97076 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | -6 | 747 | 0 | 45 | 0.943182 | 1 | 0.97076 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 0 | 788 | 0 | 4 | 0.994949 | 1 | 0.997468 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 0 | 788 | 0 | 4 | 0.994949 | 1 | 0.997468 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 0 | 788 | 0 | 4 | 0.994949 | 1 | 0.997468 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 6 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 6 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 6 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 12 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 12 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 12 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 18 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 18 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 18 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 0 | 24 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C02 | 119 | 0 | 24 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| baseline | 119 | 0 | 24 | 792 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2.77778 | 5.55556 |
| R2R-C01 | 119 | 1 | -6 | 769 | 0 | 23 | 0.97096 | 1 | 0.985266 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C02 | 119 | 1 | -6 | 769 | 0 | 23 | 0.97096 | 1 | 0.985266 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| baseline | 119 | 1 | -6 | 769 | 0 | 23 | 0.97096 | 1 | 0.985266 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C01 | 119 | 1 | 0 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C02 | 119 | 1 | 0 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| baseline | 119 | 1 | 0 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C01 | 119 | 1 | 6 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C02 | 119 | 1 | 6 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| baseline | 119 | 1 | 6 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C01 | 119 | 1 | 12 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C02 | 119 | 1 | 12 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| baseline | 119 | 1 | 12 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C01 | 119 | 1 | 18 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C02 | 119 | 1 | 18 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| baseline | 119 | 1 | 18 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C01 | 119 | 1 | 24 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| R2R-C02 | 119 | 1 | 24 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
| baseline | 119 | 1 | 24 | 791 | 0 | 1 | 0.998737 | 1 | 0.999368 | 0 | 0 | 0 | 0 | 0 | 8.33333 | 13.8889 |
