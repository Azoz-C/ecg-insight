# Phase 6C consolidated scientific results

## Classification boundary

All results below are exploratory development findings from exposed LUDB data, not independent validation, clinical accuracy or statistical significance. LUDB remains **DEVELOPMENT_OR_DESCRIPTIVE_ONLY** because NeuroKit2 0.3.0 used it in upstream parameter development. The provisional reserved cohort was not used and is not an untouched test set. The previously evaluated 105 QTDB records are also exposed.

## Latest frozen QRS comparison

The v2 aggregate [development-results-v2.json](../phase6cr2/development-results-v2.json) and pre-run [freeze](../phase6cr2/development-freeze-v2.json) were reconciled for this closure. The run used the first 12 manifest-ordered development records, leads I, II and V1, 500 Hz. All 36 planned record-leads completed.

There were 390 detected beats, 330 complete structurally interpretable QRS groups, 327 degree-one detected-R matches, three unmatched references, 63 unmatched detections, zero ambiguous matches, zero parser rejections, zero source/baseline/optional-candidate failures, and zero ineligible-support groups. LUDB's generic QRS marker is not an expert-labeled anatomical R/Q/S peak. Matching and QRS reference semantics remain provisional.

Errors are milliseconds. Coverage denominator is all 330 eligible references. Median and p95 are absolute errors; signed mean is prediction minus reference. Common better/worse/equal counts compare absolute error on 321 cases where both methods produced the endpoint(s).

| Endpoint | Baseline coverage | Candidate coverage | Baseline median / p95 / signed mean | Candidate median / p95 / signed mean | Common better / worse / equal |
|---|---:|---:|---:|---:|---:|
| QRS onset | 322/330 (97.58%) | 321/330 (97.27%) | 10 / 45.9 / +2.27 ms | 10 / 38 / +2.34 ms | 90 / 87 / 144 |
| QRS offset | 321/330 (97.27%) | 321/330 (97.27%) | 10 / 54 / −11.34 ms | 8 / 46 / −9.21 ms | 121 / 47 / 153 |
| QRS duration | 321/330 (97.27%) | 321/330 (97.27%) | 22 / 58 / −13.62 ms | 20 / 52 / −11.55 ms | 117 / 64 / 140 |

For onset, the common set is 321; baseline has one baseline-only result and candidate has no candidate-only result. Offset and duration each have 321 baseline/candidate/common results.

## Lead-stratified results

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

## Relocation, fallback and coverage

Of 390 detected beats, 345 had guarded baseline QRS pairs for candidate processing; 45 were unavailable. The candidate pair was accepted on 201/345. Baseline was retained for: proposal beyond search limit 30, Q-peak conflict 95, S-peak conflict 14, P-offset conflict 3, ambiguous slope/noise 1, and order/span conflict 1. These reasons plus 201 accepted pairs sum to 345.

Across 345 proposed pairs, onset shifts were 81 earlier, 120 later and 144 unchanged, maximum absolute shift 38 ms. Offset shifts were 57 earlier, 130 later and 158 unchanged, maximum 38 ms. A shift does not itself demonstrate improvement.

Onset coverage decreased by one result, 322/330→321/330; offset and duration stayed 321/330. Candidate did not fill any baseline-only onset.

## P/T relocation and missingness

Across 390 detected beats, baseline availability was 336 P and 329 T peaks. Both P/T v1 and close-competition v2 had 311 P and 299 T. V1 relocated 265 P and 261 T. V2 relocated 258 P and 243 T, retaining baseline on 7 close competing P, 20 close competing T and 4 wider multiple-extrema T cases. V2 changed candidate decisions but recovered no availability. These are prediction and decision counts, not reference coverage or correctness.

P/T onset/peak/offset accuracy, PR error, QT error and P-duration error remain **NOT_EVALUABLE**. No clinician-adjudicated same-beat P/T examples exist in the repository. Annotation order or proximity cannot supply missing wave identity.

## Association diagnostic

The intervening-slope diagnostic marked 13/390 contexts suspicious, 316 as having no high-slope activity and 61 unavailable. These are uncalibrated signal flags. Synthetic tests show a constructed steep event detected, a valid steep T that can be falsely flagged, and a low-slope missed beat that can escape. High slope does not establish a heartbeat or R peak.

A midpoint guard also has a documented synthetic missed-R counterexample where a wrong-cycle T/QT candidate passes. Existing R anchors and coordinates remain unchanged; no diagnostic inserts a production R event.

## Runtime and prior evidence

The v2 run took 217.65 seconds: preprocessing 145.64 s, baseline 36.78 s, full-beat QRS 2.74 s, P/T v1 3.14 s, P/T v2 3.34 s and association diagnostic 0.43 s. Python tracemalloc peak was 65,159,271 bytes, not process RSS. Two optional research quality-model files were absent, were recorded as null before the run, and existing fallback was used. This small run is not a service-capacity benchmark.

Original Phase 6C used eight 10-second lead-I records. The QRS disagreement guard did not relocate and reduced onset/duration coverage 71/72→57/72. Phase 6C-R v1 showed mixed results and is preserved separately. Priority 4R's selected method remains **PARTIALLY QUALIFIED**; the prominence candidate's 2,608 ms QT versus 528 ms example followed a missed intervening R and must not be attributed to the selected hybrid without evidence. None of these new exploratory studies reverses the earlier failed gates.
