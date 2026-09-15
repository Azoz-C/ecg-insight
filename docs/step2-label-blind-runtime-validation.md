# Step 2 — Label-blind frozen runtime validation

**Evaluation only.** Fixed BUT-QDB test subjects: **104, 111, 115**. This is a known, previously exposed benchmark, not an untouched final test. Challenge warnings remain separate from native QDB classes; all metrics below are cross-dataset severe-noise proxy evaluation, not a new classifier or evidence that Challenge `~` equals QDB C3.

Created **8,860** fixed recording-origin regions: **8,857 full 30-second regions** and **3 actual short tails**. Every region was accounted for and attempted when the frozen runtime supports its duration/finite input. No boundary depends on labels or predictions. The complete Step-1 region loop was checked against every header-derived boundary before inference.

## Region population

| Category | Regions |
| --- | ---: |
| C1_homogeneous | 937 |
| C2_homogeneous | 1232 |
| C3_homogeneous | 57 |
| mixed / transition | 955 |
| unannotated | 5676 |
| incomplete_labels | 0 |
| short_tail | 3 |

Strict homogeneous regions require all three existing, eligible native 10-second labels to be present and identical. Among the **955 mixed/transition regions**, **71 contain more than one eligible native 10-second class**: one has all three native windows eligible, and 70 have incomplete native-window coverage. The other **884** contain transitions between supplied consensus classes inside windows excluded from the original eligible-window cache. Thus 955 is the total mixed/transition exclusion count; 71 is the narrower count directly established by differing eligible 10-second labels. These distinctions are recorded explicitly rather than assigning invented labels to ineligible windows.

All 955 are excluded from View A. The 5,676 unannotated full regions are also excluded and are never treated as negatives. Every region remains in the output, and every eligible native window remains in View B. Labels were joined after boundaries were frozen; no majority vote or label-based boundary adjustment was used.

## View A — Strict homogeneous full regions

At the sole frozen threshold **0.09927344557931661**: **C3 recall 96.49%**, specificity **89.03%**, precision **18.77%**.

| Native region truth | Challenge warns | No warning |
| --- | ---: | ---: |
| C3 | 55 (TP) | 2 (FN) |
| C1/C2 | 238 (FP) | 1931 (TN) |

| Metric | Result |
| --- | ---: |
| NPV | 99.90% |
| Balanced accuracy | 92.76% |
| F1 | 31.43% |
| AUROC | 0.9777 |
| C3 AUPRC | 0.5579 |
| C3 prevalence | 2.56% |
| C1 false-warning rate | 68/937 = 7.26% |
| C2 false-warning rate | 170/1232 = 13.80% |

AUPRC is non-interpolated average precision. Rank metrics use these same frozen probabilities, without searching or selecting another threshold. Unavailable homogeneous inference: 0.

## View B — Every eligible native 10-second window

Each of the **7,898** saved windows inherits its containing fixed region's warning. Original QDB labels, predicted classes and probabilities are retained unchanged. Region-level warnings are contextual, not independent window predictions.

| Native truth | Flagged / total | Warning recall or false-warning rate |
| --- | ---: | ---: |
| C1 | 226/3369 | 6.71% |
| C2 | 654/4285 | 15.26% |
| C3 | 230/244 | 94.26% |

C3-versus-C1/C2 confusion: **TP 230, FN 14, FP 880, TN 6774**. Recall 94.26%; specificity 88.50%; precision 20.72%; balanced accuracy 91.38%. Unavailable inherited warnings: 0. Undefined values are reported unavailable, not averaged.

## QDB misses, warning coverage and staged statuses

QDB correctly predicts C3 for **13/244** native C3 windows and misses **231**. Challenge warns on **218/231 = 94.37%** of those misses; **13** receive no warning. Of these, 0 have unavailable secondary inference. This is warning coverage, not relabeling or corrected QDB predictions.

| True-C3 contingency | Windows |
| --- | ---: |
| qdb_catches_and_challenge_warns | 12 |
| qdb_catches_only | 1 |
| challenge_warns_on_qdb_miss | 218 |
| neither | 13 |

| Native truth | no_additional_warning | requires_review | poor_quality (QDB predicts C3) | unavailable |
| --- | ---: | ---: | ---: | ---: |
| C1 | 3143 | 225 | 1 | 0 |
| C2 | 3624 | 638 | 23 | 0 |
| C3 | 13 | 218 | 13 | 0 |

For true C3, `poor_quality` is a direct QDB catch; `requires_review` is a QDB miss with an additional warning; `no_additional_warning` is missed by both. An unavailable secondary result is kept explicit and supplies no operational warning. `requires_review` never becomes predicted C3.

## Subject results

| Subject | C1 / C2 / C3 windows | Flagged windows | QDB C3 recall | Challenge C3 recall | C1 false warning | C2 false warning | Rescued QDB misses |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| 104 | 133 / 62 / 0 | 21 | unavailable | unavailable | 0.00% | 33.87% | unavailable (0 misses) |
| 111 | 3107 / 4190 / 244 | 1089 | 5.33% | 94.26% | 7.27% | 15.11% | 218/231 |
| 115 | 129 / 33 / 0 | 0 | unavailable | unavailable | 0.00% | 0.00% | unavailable (0 misses) |

**Subjects 104 and 115: C3 metrics unavailable — no positive examples. All 244 native C3 positives remain concentrated in subject 111.** No undefined recall is averaged. Repeated windows/regions from one subject are not independent clinical validation samples; no independence-based confidence intervals are asserted.

## Actual short tails

| Recording | Start–end (s) | Duration | Probability | Flag / status | Eligible C1/C2/C3 windows | Native consensus seconds C0/C1/C2/C3 |
| --- | --- | ---: | --- | --- | --- | --- |
| 104001 | 87150–87178 | 28 s | 0.004072 | No / limited_duration | 0 / 0 / 0 | 28 / 0 / 0 / 0 |
| 111001 | 90630–90645 | 15 s | 0.917673 | Yes / limited_duration | 0 / 0 / 1 | 0 / 0 / 0 / 15 |
| 115001 | 87930–87934 | 4 s | unavailable | unavailable | 0 / 0 / 0 | 4 / 0 / 0 / 0 |

Tail durations: [28.0, 15.0, 4.0] seconds; 1 flagged, 1 unavailable. Counts only: three tails cannot support a separate performance claim. Frozen equal 5–10-second partitions are retained (a 15-second tail uses two 7.5-second windows, not a cached 10-second window plus a fabricated remainder). Tails are excluded from View A; their eligible native windows remain in View B.

## Comparison with prior label-informed homogeneous segments

Old View-A-like result: **59/61 C3 = 96.72% recall**, **89.10% specificity**. New fixed-grid View A: **96.49% recall**, **89.03% specificity**. Changes: -0.23 and -0.07 percentage points respectively. The fixed deployment segmentation retains similar homogeneous-region performance: recall falls by only 0.23 percentage points and specificity by 0.07 points. This is a descriptive comparison of different region populations, not evidence of clinical equivalence.

Old all-miss warning coverage was **169/231 = 73.16%**; new coverage is **218/231 = 94.37%** (+21.21 percentage points). The old primary regions covered only 175 of 231 QDB misses; the new accounting includes every eligible window. Different region populations and coverage prevent interpreting this as a causal model improvement/degradation. Old boundaries were ground-truth homogeneous; new boundaries are fixed and label-blind. No tuning followed these results.

## Reuse, runtime equivalence and integrity

Reused **7,897** exactly aligned cached QDB SQI windows. Computed **18,679** missing Challenge input windows, including unannotated/transition context and nonmatching tails, using the unchanged extractor. The full three recording payloads were streamed once and checked against retained published SHA-256 values; only temporary format-16 bytes were written. No unrelated dataset was accessed. 3 cached-window spot checks passed (maximum finite difference 0); 6 actual-runtime cached-feature region checks passed (maximum probability difference 0).

The sole cache configuration difference is mains frequency. Challenge retains no powerline aggregate; its unavailable mains feature is restored to None, while all retained SQIs are unchanged. Frozen feature order, aggregation, missing indicators, imputation, scaling and calibration use the website helpers. QDB probabilities come directly from the frozen saved prediction table, with no new overall class.

All 139 protected runtime, UI, model, evaluation-source and input hashes matched before/after. An independent output check verified every region boundary, status and frozen-threshold flag; all 7,898 original QDB labels/classes/probabilities and inherited statuses; both confusion matrices; rescue counts; and temporary-waveform removal. Frozen model hashes:

| Model | SHA-256 |
| --- | --- |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

The compact [machine-readable result](../backend/research/results/step2-label-blind-runtime-validation.json) retains all region boundaries/probabilities/flags and every eligible window's original label/class/probabilities, inherited warning and staged status using column-defined rows. The evaluation entry point is `backend/research/validate_label_blind_runtime.py`. Reproduce the numeric results with `.venv/Scripts/python.exe -m research.validate_label_blind_runtime` from backend in a fresh workspace copy without these two output files; existing outputs are never overwritten. The final descriptive comparison and label-coverage explanation were authored from the frozen result without rerunning inference.

**No retraining, recalibration, threshold search/change, coefficient/feature/runtime/UI/assistant changes, deployment or old experiment rerun. Stop after this evaluation; no Step 3 or retraining.**
