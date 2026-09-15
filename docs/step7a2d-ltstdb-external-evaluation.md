# Step 7A.2d — Frozen Stage-A external replication on LTSTDB

C. External evidence UNDERMINES Stage-A transportability.

**DO NOT PROCEED to Stage B yet.** At the unchanged 0.5 threshold, the model missed 960/1,306 severe-unreadability positives (73.51%). Equal-patient sensitivity was 20.12%, with zero sensitivity in two patients and only 1.20% in another. This is adverse external evidence despite higher specificity and useful score ordering within some patients. No clinical acceptance threshold was introduced.

## Locked design and local integrity

All **28 required DAT/HEA/STA/ATR files are present and nonzero**. Format-212 DAT byte lengths agree with header sample/channel counts. STA and ATR samples are monotonic, inside their corresponding header bounds, and use 250 Hz. The previously missing s20601.atr and s20621.dat are now available. No old preflight or dataset search was repeated.

The official facts supplied as already verified in the user instructions are the authority for this run: record form sNxxxy identifies patient xxx and recording y; the seven patients are 029, 056, 057, 060, 062, 076 and 080. `(urdN` / `urdN)` delimit channel-N unreadability, including longer noisy periods in which all beats could be rejected. This run did not independently rediscover these source statements.

Only **channel 0** was selected before inference. Every candidate is a recording-origin 2,500-sample window at **250 Hz**, using exact half-open sample intervals. Positives fit entirely within one channel-0 URD pair. No partial tails, sliding windows, shifted boundaries, majority labels, other-channel evaluation or model-dependent selection were used.

Controls are **same-subject readable comparison proxies**, not source-certified clean ECG. They have no channel-0 URD overlap, their entire 10 seconds is at least 7,500 samples (30 seconds) from every channel-0 URD boundary, and they contain at least one reference beat in [start,end). ATR was used only for timebase and control beat evidence; it did not define positives or a detector-performance target. No additional severe state had a clearly documented interpretation in the supplied facts, so control condition 6 supplied no additional exclusions. Unknown STA strings were not interpreted.

For each chronological candidate list, k=min(250, positive count). If subsampling is needed, choose indices floor(i*(n-1)/(k-1)), i=0,...,k-1; controls use the same formula and exactly k rows. The saved manifest contains row identities and control beat counts only; it was frozen before SQIs and inference. Counts exactly match the supplied estimates.

Manifest frozen UTC: `2026-09-15T15:20:05.041884+00:00`. Inference/extraction began UTC: `2026-09-15T15:21:27.836251+00:00`. Manifest SHA-256: `9fb88ca45de232b90d7d3806985e4b9952940d3b55eb54b1b0b68dcb6ad3ecee`. The manifest remained unchanged. Independent geometry checks verified every selected row. Patient independence follows the supplied naming authority; correlated windows within a patient are not independent replications.

| Patient / record | Lead 0 | Positive candidates | Control candidates | Positive selected/scored | Control selected/scored |
|---|---|---:|---:|---:|---:|
| 029 / s20291 | MLIII | 11 | 8259 | 11/11 | 11/11 |
| 056 / s20561 | V4 | 1374 | 7112 | 250/250 | 250/250 |
| 057 / s20571 | V5 | 2524 | 5068 | 250/250 | 250/250 |
| 060 / s20601 | V4 | 59 | 8453 | 59/59 | 59/59 |
| 062 / s20621 | V4 | 236 | 8138 | 236/236 | 236/236 |
| 076 / s30761 | E-S | 261 | 7894 | 250/250 | 250/250 |
| 080 / s30801 | E-S | 2102 | 6344 | 250/250 | 250/250 |

Total: **1,306 positives + 1,306 controls = 2,612 scored windows from seven independent patients**. The cap limits dominance but does not give equal window totals; the macro results below give each patient equal weight.

## Frozen execution and coverage

Existing `research.stage7a_model.stage0` inspected each selected digital segment with the format-212 missing sentinel -2048. Available input underwent only header gain/baseline conversion to native mV, followed by existing `app.quality.features.extract_features` and `research.stage7a_model.score_features`. Reads requested channel 0 and precisely 2,500 samples each; entire recordings were never loaded. The extractor retains its existing internal filtering and detector normalization; no external normalization or resampling was added.

The exact frozen Stage-A artifact supplies feature order, imputation medians, six coefficients, intercept, missing indicators, supported patterns, QualityConfig and threshold. Order: spectral_sqi, detector_agreement_sqi, template_correlation_mean, followed by their missing flags. QualityConfig remains 10 seconds/50 Hz mains with acquisition rails and amplitude resolution unset. The extractor may calculate its standard companion SQIs, but only the three frozen core SQIs and their flags enter Stage A. No feature search or additional model was used.

**Stage 0: available 2,612; signal_invalid 0; cannot_evaluate 0**, all reason `signal_available`. Every patient has zero exclusions. **Stage A: scored 2,612; abstained 0**, with zero abstentions in each patient and proxy class. No unavailable input received a fabricated probability. Coverage is 100% for both classes and every patient. Row-level validity, reasons, three features, missingness, frozen logits and predictions are retained in the JSON.

## Pooled metrics and equal-patient results

All metrics below use scored rows; selected/scored denominators happen to coincide. Positive truth means the LTSTDB severe-unreadability proxy, negative truth means the study-defined readable comparison proxy.

| Truth proxy | Predicted unreliable | Predicted usable |
|---|---:|---:|
| Unreadable | TP 346 | FN 960 |
| Readable comparison | FP 99 | TN 1207 |

| Metric | Pooled windows | Equal-patient macro |
|---|---:|---:|
| Unreadable-proxy sensitivity | 26.49% | 20.12% |
| Readable-proxy specificity | 92.42% | 94.33% |
| Balanced accuracy | 59.46% | 57.22% |
| Precision / PPV | 77.75% | Not requested |
| NPV | 55.70% | Not requested |
| F1 | 39.52% | Not requested |
| AUROC | 0.7516 | Not requested |
| AUPRC (average precision) | 0.7333 | Not requested |

Each macro average has all **7/7** defined patient metrics and assigns each patient weight 1/7. PPV and AUPRC depend on the deliberately balanced 50% research prevalence; NPV and F1 also reflect this sampling. AUPRC is sklearn average precision, not trapezoidal integration. Scores are not calibrated deployment risks.

| Patient | TP | FN: false usable | FP: false unreliable | TN | Sensitivity | Specificity | Balanced accuracy | AUROC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 029 | 0 | 11 | 0 | 11 | 0.00% | 100.00% | 50.00% | 0.8926 |
| 056 | 36 | 214 | 20 | 230 | 14.40% | 92.00% | 53.20% | 0.8438 |
| 057 | 3 | 247 | 7 | 243 | 1.20% | 97.20% | 49.20% | 0.8285 |
| 060 | 0 | 59 | 0 | 59 | 0.00% | 100.00% | 50.00% | 0.8322 |
| 062 | 102 | 134 | 4 | 232 | 43.22% | 98.31% | 70.76% | 0.8163 |
| 076 | 14 | 236 | 7 | 243 | 5.60% | 97.20% | 51.40% | 0.7423 |
| 080 | 191 | 59 | 61 | 189 | 76.40% | 75.60% | 76.00% | 0.8322 |

Poor fixed-threshold sensitivity appears across patients rather than being confined to one long record: 029 and 060 miss every selected positive; 057 misses 247/250; 076 misses 236/250; 056 misses 214/250. Patient 080 has the highest sensitivity (76.40%) but the lowest specificity (75.60%) and contributes 61/99 control false alarms. Within-patient AUROCs of 0.7423–0.8926 show some score ordering, but do not rescue the frozen operating point or justify a post hoc threshold change.

## Missingness and prior failure-mode replication

Missingness order is spectral/agreement/template. All patterns other than `000` and `001` occur **zero** times in every patient and class. No Stage-0 exclusion left features unextracted.

| Patient | Positive 000 | Positive 001 | Control 000 | Control 001 |
|---|---:|---:|---:|---:|
| 029 | 11 | 0 | 11 | 0 |
| 056 | 250 | 0 | 250 | 0 |
| 057 | 250 | 0 | 250 | 0 |
| 060 | 59 | 0 | 59 | 0 |
| 062 | 236 | 0 | 236 | 0 |
| 076 | 250 | 0 | 250 | 0 |
| 080 | 244 | 6 | 250 | 0 |

Totals: **000 = 2,606** (1,300 positives, 1,306 controls); **001 = 6** (six positives in **one patient, 080**, zero controls). All six 001 rows were called unreliable; p10/median/p90 probabilities were 0.8730/0.8934/0.9130. Pattern 001 is supported by the saved model, so it does not trigger abstention. No unsupported pattern occurred; that abstention policy remains intact but was not exercised by this cohort.

All **960 false-usable positives and 99 false-unreliable controls have complete 000 evidence**. The prior subject-114 missing-template misses and subject-111 missing-template control false alarms were not observed here. This does not resolve that issue: 001 again lacks independent positive-patient diversity, and there are no 001 controls. The present frozen final model also differs from the held-114 LOSO model implicated in the earlier development failure.

## Error margins

| Error cohort | N | Probability p10 | Median | p90 | Logit p10 | Median | p90 |
|---|---:|---:|---:|---:|---:|---:|---:|
| False usable unreadable | 960 | 0.0080 | 0.0237 | 0.2475 | -4.8256 | -3.7174 | -1.1118 |
| False unreliable readable | 99 | 0.5469 | 0.8843 | 0.9897 | 0.1881 | 2.0340 | 4.5731 |

Misses are predominantly strongly on the usable side: their median p is 0.0237 and even their 90th percentile is 0.2475. False alarms mix boundary-adjacent scores with strongly unreliable scores (median 0.8843). These describe model-score margins, not calibrated certainty. The result is not merely a collection of rounding-level threshold errors. No cutoff or calibration search was conducted.

## Minimal feature-distribution comparison

S/A/T denote spectral SQI, detector agreement and template mean. Values are finite medians; six positive templates are absent in 080, leaving 244 finite values there. Other cells have all selected values.

| Patient | Positive S | Positive A | Positive T | Control S | Control A | Control T |
|---|---:|---:|---:|---:|---:|---:|
| 029 | 0.1906 | 1.0000 | 0.8892 | 0.5124 | 0.7000 | 0.9842 |
| 056 | 0.6977 | 0.4348 | 0.8436 | 0.6414 | 0.5556 | 0.9738 |
| 057 | 0.5592 | 0.4091 | 0.9881 | 0.5204 | 0.9231 | 0.9934 |
| 060 | 0.0704 | 1.0000 | 0.9660 | 0.3735 | 1.0000 | 0.9925 |
| 062 | 0.4720 | 0.7619 | 0.6914 | 0.4801 | 0.5714 | 0.9626 |
| 076 | 0.2880 | 0.8000 | 0.8790 | 0.3045 | 1.0000 | 0.9521 |
| 080 | 0.1318 | 0.7143 | 0.4415 | 0.5972 | 0.9091 | 0.7846 |

Positive-proxy template medians span 0.4415–0.9881. Patients 057 and 060 retain high template medians (0.9881 and 0.9660) despite URD truth and have near-zero sensitivity. Their observed-template values push toward usable under the saved negative template coefficient. Patient 080 has a lower positive template median (0.4415) and higher sensitivity, but its controls also have a lower template median (0.7846) and more false alarms. Agreement in positive proxies ranges from 0.4091 to 1.0000, and spectral medians from 0.0704 to 0.6977.

These independent patients reproduce descriptive patient-dependent feature differences. Existing Step-7A.1 context reported high observed templates in subject-111 C3 misses (median 0.7761) and lower usable templates in subject 124 (0.8020), consistent with the same directions seen here. This is descriptive comparison across different proxy targets, not equivalence of labels or proof that the same physical artifact caused each error. High agreement/template values describe detector and retained-template behavior; they do not independently establish whole-window QRS identifiability. No BUT-QDB analysis was rerun.

## Scientific limits, decision and integrity

This is **external severe-unreadability proxy evaluation**, not C3 accuracy, clinical validation or universal QRS-quality validation. URD annotations and readable controls are asymmetric proxies; controls may retain noise, and unrecognized STA quality states could not be excluded. Only seven selected patients were studied, 029 has 11 positives from one URD interval, and serially correlated windows do not create additional independent subjects. No naive independent-window confidence intervals were calculated. The missing-template stratum remains inadequately replicated.

**C. External evidence UNDERMINES Stage-A transportability. DO NOT PROCEED to Stage B yet.** The frozen model frequently calls annotated unreadable intervals usable across several independent patients, often with strongly wrong scores. The primary finding is poor transfer of the prespecified operating point to this proxy target; the experiment does not identify a validated model remedy. No model modification follows this result.

Checks: every selected identity independently satisfies its annotation/beat constraints; confusion matrices agree with sklearn; all denominators reconcile; frozen logits reconstruct saved probabilities within 1e-14; manifest and four model hashes match before/after; reused Stage-0/quality code hashes match; input file sizes/mtimes and header/annotation hashes match. Zero extractor warnings. No whole-record waveform hash or payload scan was performed.

| Frozen model | Unchanged SHA-256 |
|---|---|
| stage7a-qrs-usability-logistic-research.json | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

**No retraining, calibration, threshold changes, feature changes, model-dependent selection, Challenge-model inference, BUT-QDB rerun, Stage-0 changes, Stage-B implementation, runtime/UI/importer/filter/R-peak changes, or training-data modifications.** Only the three requested artifacts were created: this report, the evaluation JSON and the selection CSV. Previous research artifacts remain untouched.

Runtime versions: python 3.13.14, wfdb 4.3.1, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5, scikit-learn 1.9.0. Reused execution entry points and code hashes are recorded in the JSON. This report and JSON summarize the single completed frozen evaluation; no inference was repeated to obtain the summaries.

Stop after Step 7A.2d.
