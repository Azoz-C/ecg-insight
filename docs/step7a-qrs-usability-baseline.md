# Step 7A — Stage 0 and QRS-usability logistic baseline

**Research / Experimental; not deployed.** Native BUT-QDB C3 is QRS unreliable (positive); C1/C2 are usable (negative). No Stage B, frozen-QDB replacement, Challenge changes or external-data fitting. This is exploratory work on known/exposed benchmarks; no certified untouched final source exists.

## Locked experiment

Nine development subjects: 100, 103, 105, 113, 114, 118, 123, 124, 125. Each LOSO model uses the other eight subjects only; the final model uses all nine. Validation 121, 122, 126 and test 104, 111, 115 remain fit-excluded and are evaluated only after the final model is saved and hashed.

Predictor order: `spectral_sqi, detector_agreement_sqi, template_correlation_mean, spectral_sqi_missing, detector_agreement_sqi_missing, template_correlation_mean_missing`. `template_correlation_mean` is the existing cache name for template-mean correlation. Existing Welch spectral ratio, XQRS/GQRS agreement and retained-template mean are reused verbatim. No other predictors. Numeric ranges remain [0,1], [0,1], [-1,1]; binary missing flags are unstandardized. No clamping or z-score scaling.

One L2 logistic configuration: scikit-learn **1.9.0**, `C=1`, `solver=lbfgs`, `l1_ratio=0` (L2 in this version), `tol=1e-8`, `max_iter=1000`, intercept enabled/unpenalized, seed 20260914, `class_weight=None`. Objective: weighted sum of logistic losses + ||beta||²/(2C). No search. Descriptive threshold **0.5**, explicitly requested for this run; Step 6 specified no threshold. No calibration fit: these are **uncalibrated baseline probabilities** under class-and-subject weighting, not deployment risk.

## Stage 0 and inclusion

Raw exact equality is checked before affine conversion, normalization, filtering or imputation. Empty/zero-finite input is signal_invalid/no_information; fully finite constant input is signal_invalid/constant_no_information. Unreadable/invalid timebase, partial missingness and unsupported duration are cannot_evaluate with separate reasons. Native format-16 missing sentinels are recognized before scaling. Near-flat variable data, plateaus/clipping and noisy variable ECG are not automatically rejected. Invalid input/timebase takes precedence; partial missingness takes precedence over constancy of its finite subset. Supported duration is exactly round(10×fs) samples, allowing only sample rounding, not a tunable duration band.

| Population | Cached native windows | Stage-0 available | Stage-0 exclusions | Stage-A scored |
| --- | ---: | ---: | ---: | ---: |
| development_oof | 23061 | 23061 | 0 | 23061 |
| validation | 598 | 598 | 0 | 598 |
| test | 7898 | 7898 | 0 | 7896 |

Stage-0 reasons: {"development_oof": {"signal_available": 23061}, "validation": {"signal_available": 598}, "test": {"signal_available": 7898}}. Exclusions remain in all-input counts; no learned probability is supplied after a gate failure. Source-label conflicts, if any, remain explicit rather than changing labels.

Reused 31,557 cached SQI rows; **no SQI recomputation**. Read only BUT-QDB raw members to verify validity, exact waveform identities and cached label/time provenance, using the existing packed-window utility. Unambiguous supplied fourth-stream consensus windows exactly reproduce the cache. Mixed/unannotated windows and true recording tails are outside this native training population; 140,777 full native-grid windows were excluded by that retained label-eligibility rule. Temporary waveform files were removed.

## Development target support and weighting

| Subject | C1+C2 usable | C3 unreliable | Share of development C3 | Final-fit weight mass fraction |
| --- | ---: | ---: | ---: | ---: |
| 100 | 8263 | 20 | 0.41% | 15.56% |
| 103 | 515 | 0 | 0.00% | 5.56% |
| 105 | 8120 | 4733 | 97.39% | 15.56% |
| 113 | 246 | 2 | 0.04% | 15.56% |
| 114 | 274 | 82 | 1.69% | 15.56% |
| 118 | 175 | 0 | 0.00% | 5.56% |
| 123 | 189 | 0 | 0.00% | 5.56% |
| 124 | 194 | 23 | 0.47% | 15.56% |
| 125 | 225 | 0 | 0.00% | 5.56% |

Weights are `1/(2*S_y*n_subject_y)`, normalized to mean one independently in each fit. Nine subjects contribute usable windows and five contribute C3. Each target receives normalized weight mass 11,530.5; effective weighted sample size **162.52**. The JSON retains raw counts, contributing subjects, full per-subject/class weight masses, medians, missing patterns and coefficients for every fold. No automatic class balancing, oversampling or duplicated training rows. Weighting creates no new independent subjects; subject 113's two C3 windows receive substantial leverage.

## Performance

AUROC and AUPRC/AP are primary discrimination measures. The other decisions use only 0.5. All metrics are unweighted evaluation summaries; training weights are not used to disguise observed benchmark prevalence. Undefined values remain unavailable.

| Metric | Development LOSO pooled | Original validation | Original test |
| --- | ---: | ---: | ---: |
| C1+C2 usable windows | 18201 | 478 | 7654 |
| C3 unreliable windows | 4860 | 120 | 244 |
| AUROC | 0.9943 | 1.0000 | 0.9686 |
| AUPRC / average precision | 0.9735 | 1.0000 | 0.5761 |
| Sensitivity | 98.72% | 100.00% | 90.53% |
| Specificity | 98.37% | 98.95% | 91.48% |
| Balanced accuracy | 98.55% | 99.48% | 91.01% |
| Precision / PPV | 94.17% | 96.00% | 25.23% |
| NPV | 99.65% | 100.00% | 99.67% |
| F1 | 96.39% | 97.96% | 39.46% |
| Brier score | 0.0136 | 0.0052 | 0.0685 |
| Log loss | 0.0616 | 0.0202 | 0.2299 |
| C3 incorrectly called usable | 62 | 0 | 23 |
| False-usable fraction of all native C3 | 1.28% | 0.00% | 9.43% |
| Scored coverage | 100.00% | 100.00% | 99.97% |

Test metrics are conditional on **7,896 scored windows: 7,653 usable and 243 C3**. Of all **244 native test C3**, 220 are called unreliable, **23 are incorrectly called usable**, and **one abstains**. Sensitivity is **220/243 = 90.53%** among scored C3; all-native C3 identification is **220/244 = 90.16%**. False usable is **23/244 = 9.43%** of all native C3 (9.47% of scored C3). Abstention is a separate outcome and does not disappear from all-input coverage.

Confusion entries are TP / FN / FP / TN:

- development_oof: **4798 / 62 / 297 / 17904**.
- validation: **120 / 0 / 5 / 473**.
- test: **220 / 23 / 652 / 7001**.

| Population / held-out subject | Usable | C3 | Sensitivity | Specificity | AUROC | AUPRC/AP | C3 called usable |
| --- | ---: | ---: | --- | --- | --- | --- | ---: |
| development_oof / 100 | 8263 | 20 | 70.00% | 99.15% | 0.9931 | 0.3188 | 6 |
| development_oof / 103 | 515 | 0 | unavailable | 100.00% | unavailable | unavailable | 0 |
| development_oof / 105 | 8120 | 4733 | 99.24% | 98.17% | 0.9967 | 0.9910 | 36 |
| development_oof / 113 | 246 | 2 | 100.00% | 98.37% | 1.0000 | 1.0000 | 0 |
| development_oof / 114 | 274 | 82 | 75.61% | 100.00% | 0.8659 | 0.8923 | 20 |
| development_oof / 118 | 175 | 0 | unavailable | 99.43% | unavailable | unavailable | 0 |
| development_oof / 123 | 189 | 0 | unavailable | 100.00% | unavailable | unavailable | 0 |
| development_oof / 124 | 194 | 23 | 100.00% | 62.37% | 0.9924 | 0.9638 | 0 |
| development_oof / 125 | 225 | 0 | unavailable | 100.00% | unavailable | unavailable | 0 |
| validation / 121 | 155 | 0 | unavailable | 100.00% | unavailable | unavailable | 0 |
| validation / 122 | 107 | 120 | 100.00% | 99.07% | 1.0000 | 1.0000 | 0 |
| validation / 126 | 216 | 0 | unavailable | 98.15% | unavailable | unavailable | 0 |
| test / 104 | 195 | 0 | unavailable | 88.21% | unavailable | unavailable | 0 |
| test / 111 | 7297 | 244 | 90.53% | 91.38% | 0.9680 | 0.5789 | 23 |
| test / 115 | 162 | 0 | unavailable | 100.00% | unavailable | unavailable | 0 |

LOSO subjects without C3: 103, 118, 123, 125. Their C3 sensitivity and ranking metrics are unavailable, never zero or averaged as defined estimates. All original test C3 examples are from subject 111.

## Missingness and calibration

Finite medians are learned from each training partition only. All-missing training features fail explicitly. Unseen combinations, all-core-missing evidence and unsupported finite ranges abstain rather than supplying a confident label; raw cache values remain unchanged. Missing reason subtypes were not recorded by the original cache and are not invented retrospectively. A missing template or detector is not a C3 target.

The final training set supports patterns `000` (22,987 windows) and `001` (74 windows; template alone missing). All LOSO/validation inputs have supported patterns. Exactly two test windows from subject 111 have unseen `011` (detector and template missing, spectral available): 25310–25320 s (C2) and 90630–90640 s (C3). Both correctly abstain with null probability; no missing target or retrospective cause is invented. There were no all-missing training-feature failures or out-of-range numeric feature repairs.

Stage-A status counts: {"development_oof": {"available": 23061}, "validation": {"available": 598}, "test": {"available": 7896, "unseen_missingness_pattern": 2}}. Missing-pattern bits follow spectral/agreement/template order. Pattern-specific metrics, abstention coverage and fixed ten-bin calibration tables are retained in the JSON.

The complete fixed-bin calibration table is retained in the machine-readable result; Brier score and log loss are reported above.

The test 0.9–1.0 bin has 586 windows with mean predicted probability **0.9474** but observed C3 fraction **0.2850**. Together with test Brier **0.0685** and log loss **0.2299**, this demonstrates that strong ranking and low pooled development loss do not establish calibrated test risk. No calibrator was fitted.

## Integrity and progression

**40 targeted tests and lint passed.** Post-export verification checked every native row, all ten fit states without refitting, each fold’s group exclusions/medians/weights, all confusion matrices and both abstentions. Serialized probabilities agreed within 1.0e-15. All **322 protected files** remained unchanged, and 36 header/annotation checksums matched the published manifest. Stage-0 validity tests are mathematical property checks; this native cohort contained no invalid windows and cannot establish clinical validity sensitivity/specificity.

A header-gain assumption was corrected during preflight before any fit; that zero-fit correction is retained in the protocol. Each original header’s gain/baseline is honored for canonical waveform identity after raw constancy checks. No outcome-driven configuration change occurred.

The exact protocol and file hashes were saved before fitting. Each LOSO fit excludes its held-out subject from weighting, medians, coefficients and missing-pattern support; validation/test/external subjects never enter those operations. There is no fitted scaling, calibration or threshold selection. Exact nonconstant waveform hashes cannot cross subjects; record ancestry and subject grouping are preserved. All frozen models, Stage-1 runtime, importer, filtering, R-peak code, frontend and prior research artifacts passed before/after SHA-256 checks.

| Frozen model | Unchanged SHA-256 |
| --- | --- |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

**NO-GO / investigate Stage A first**. Pooled LOSO ranking is strong and no positive-subject fold fails completely, but 6/20 C3 windows in subject 100 and 20/82 in subject 114 are incorrectly called usable. Subject 124 specificity is only 62.37%, with Brier score 0.2943 and log loss 1.3992. Subject 105 contributes 97.39% of development C3, so the pooled result understates these weaknesses. Validation is strong but all its positives belong to subject 122. The exposed test has AUPRC 0.5761, PPV 25.23%, 23 false-usable C3 windows and one abstained C3 window; probabilities substantially overestimate observed test C3 frequency. Investigate Stage-A subject stability, false-usable errors and probability interpretation before adding morphology routing. Nothing is retuned or started in this run.

Limitations: five development subjects contribute C3; thousands of adjacent windows are not thousands of independent people. Source splits and earlier SQI design are already exposed; the native usability target has no new clinical adjudication. Class-and-subject weighting changes the loss prior and does not yield deployment-calibrated risk. There is no external/generalization or clinical claim.

Artifacts: `backend/research/models/stage7a-qrs-usability-logistic-research.json` and `backend/research/results/step7a-qrs-usability-results.json`. The result uses column-defined per-window rows linked to the immutable feature cache, and retains fold models and weighting/preprocessing audits. Run `python -m research.stage7a_qrs_usability` from backend in a fresh workspace copy without these outputs to reproduce numeric results; the final progression judgment is authored after the result is frozen.

**Stopped at Step 7A. No Stage B, frozen-model replacement, Challenge modification or deployment.**
