# Step 7A.3a — Controlled Stage-A feature redesign

**Verdict: MIXED.** Model B improves equal-subject sensitivity, specificity and balanced accuracy, with substantial gains in subjects 105 and 114 and fewer template-missing errors. However, subject 100 sensitivity falls from 65% to 55%, subject 124 specificity remains 67.01%, and several coefficients remain sensitive to the held-out subject. This is development-LOSO evidence only, not external or clinical validation.

## Authorized feature and synthetic gate

Implemented `clifford_bas_sqi` in [stage7a3_features.py](../backend/research/stage7a3_features.py): **1 − P(0–1 Hz)/P(0–40 Hz)**, termed **“Clifford-style basSQI using the repository's existing Welch PSD integration.”** Higher values mean less relative baseline contamination. This is not a bit-for-bit reproduction of the historical implementation. The native BUT-QDB rate of **1,000 Hz** was retained, rather than adding the historical 125-Hz downsampling step.

PSD uses the existing convention: constant segment detrending, periodic Hann window, min(window length, round(4×fs)) samples rounded down to even, 50% overlap and density scaling. The existing `spectral.band_power` helper interpolates band endpoints and uses trapezoidal integration. Input is calibrated ECG in native uV, with no prior high-pass/baseline correction, resampling, new normalization or clipping. Constant detrending removes DC as already prespecified.

Invalid/nonfinite/short (<5 s) input, Nyquist below 40 Hz, exact constants and nonpositive reference power yield unavailable values. Missing is never replaced with zero. Meaningful out-of-range values trigger an investigation error; small excursions are returned without clipping. All 23,061 observed values were within [0,1], from 0.0171786 to 0.9999476.

Existing `baseline_wander_ratio` and all production SQI-v2 behavior remained untouched. Existing cached `kurtosis_sqi` was reused unchanged: `scipy.stats.kurtosis(raw, fisher=False, bias=True)`, ordinary Pearson **m4/m2²**, without added filtering, excess subtraction, correction, clipping or transformation. It operates on the original calibrated input used by the cache. Larger kurtosis has no universal good/bad ECG interpretation.

Before any BUT-QDB examples were parsed, the six prespecified signal checks passed. Synthetic basSQI values:

| Check | Result |
|---|---|
| Pure 0.5 Hz | 1.11×10⁻¹⁶, effectively zero |
| Pure 10 Hz | 1.0000 |
| 10 Hz + 0.5 Hz amplitudes 0, 0.25, 0.5, 1, 2, 4 | 1.0000, 0.9412, 0.8000, 0.5000, 0.2000, 0.0588; strictly decreasing |
| Exact constant; NaN/Inf; short input | Unavailable |
| Same two-tone mixture at 125/250/1,000 Hz | Approximately 0.5000 at all three rates |

**10 unit tests passed**, including input immutability, affine physical-unit consistency, fold-only imputation/scaling, zero-SD handling and all-missing failure handling. Ruff passed. Two test-client deprecation warnings were unrelated to the feature or experiment. Tests did not fit models.

## Data firewall, reuse and pre-fit lock

Only development subjects **100, 103, 105, 113, 114, 118, 123, 124, 125** entered the experiment. The mixed immutable CSV was streamed using its subject-key prefix; nondevelopment lines were discarded before parsing labels/features into examples. No validation/test ECG payload or candidate prediction, LTSTDB example, or LTSTDB-result file was loaded. Provenance audit metadata and full-cache integrity hashes do not contribute examples or fitting statistics.

The original three features, kurtosis and descriptive existing baseline ratio were reused from the cache. Only the new basSQI was extracted. For each of 12 development recordings, original consensus annotations reproduced the cached native 10-second recording-origin windows exactly. Native integer input passed existing Stage 0 before header gain/baseline conversion. Selected windows were decoded in small buffers. DEFLATE required streaming intervening bytes, which were hashed/discarded without waveform decoding; selected recording payloads passed CRC and the published SHA-256 values. No temporary waveform dataset was created.

**23,061 windows:** 18,201 usable (C1+C2), 4,860 C3. Stage-0 exclusions **0**; A/B abstentions **0/0**; all folds fit and converged. Five subjects contribute C3; 113 has only two C3 windows, and 105 contributes 4,733/4,860 (97.39%) of pooled C3 windows. Subject-level summaries therefore carry primary weight.

| Subject | C1 | C2 | C3 |
|---|---:|---:|---:|
| 100 | 5752 | 2511 | 20 |
| 103 | 480 | 35 | 0 |
| 105 | 5243 | 2877 | 4733 |
| 113 | 186 | 60 | 2 |
| 114 | 225 | 49 | 82 |
| 118 | 125 | 50 | 0 |
| 123 | 184 | 5 | 0 |
| 124 | 52 | 142 | 23 |
| 125 | 225 | 0 | 0 |

Protocol saved at **2026-09-15T16:04:11.622771+00:00**, before data preparation and all 18 fits. Formula, PSD convention, exact source/test/feature-code hashes, feature orders, target, subjects, weighting, preprocessing and logistic parameters are retained in the result JSON. No outcomes were used to revise the specifications.

- **A:** spectral_sqi, detector_agreement_sqi, template_correlation_mean + three binary missing indicators.
- **B:** the same three + clifford_bas_sqi, kurtosis_sqi + five binary missing indicators.
- Each fold trains on the other eight subjects. Finite training medians impute continuous features; unweighted training means and population SDs (ddof=0) then standardize them. Held-out data use exactly those statistics. Flags remain unscaled. SD=0 would use divisor 1; no continuous zero-SD or all-missing column occurred.
- Saved missing-pattern support follows Stage 7A: unseen held-out patterns abstain, never infer class from missingness. No unseen pattern occurred.
- Existing weights: 1/(2×S_y×n_subject,y), normalized to training mean one, recomputed per fold and shared by A/B.
- Logistic regression: L2, C=1, lbfgs, intercept, tol=1e-8, max_iter=1000, class_weight=None, random_state=20260914; sklearn 1.9 expresses L2 using l1_ratio=0. Threshold stays **0.5**. There were exactly **18 fits**, no final all-development fit and no ablations.

The fair comparison is standardized A versus standardized B. The previous unstandardized frozen Stage-7A model was not rescored or treated as an identical-preprocessing comparator.

## Pooled and equal-subject results

All 23,061 rows were scored by both models. Metrics use native C3 as positive truth. Scores are research probabilities under class/subject-weighted fitting, not calibrated clinical risk. AUPRC is average precision. Pooled OOF rankings combine different fold models and are secondary to subject-level results.

| Pooled OOF metric | A: standardized 3 | B: standardized 5 |
|---|---:|---:|
| TP | 4791 | 4848 |
| FN | 69 | 12 |
| FP | 291 | 169 |
| TN | 17910 | 18032 |
| sensitivity | 98.58% | 99.75% |
| specificity | 98.40% | 99.07% |
| balanced_accuracy | 98.49% | 99.41% |
| precision | 94.27% | 96.63% |
| NPV | 99.62% | 99.93% |
| F1 | 96.38% | 98.17% |
| AUROC | 0.993914 | 0.998029 |
| AUPRC | 0.968407 | 0.989237 |
| Brier | 0.0135352 | 0.00696072 |
| log_loss | 0.0646386 | 0.0357451 |

| Equal-subject macro | Subjects included | A | B |
|---|---|---:|---:|
| sensitivity | 100, 105, 113, 114, 124 | 86.51% | 90.75% |
| specificity | 100, 103, 105, 113, 114, 118, 123, 124, 125 | 95.40% | 96.04% |
| balanced_accuracy | 100, 105, 113, 114, 124 | 89.17% | 91.87% |

Macro sensitivity rises **4.24 percentage points**, specificity **0.64 points**, and balanced accuracy **2.70 points**. Macro BA averages only the five subjects with both classes; it is not the mean of macro sensitivity over five and macro specificity over nine. Undefined metrics remain undefined rather than zero.

| Subject | Usable/C3 | TP/FN/FP/TN A | TP/FN/FP/TN B | Sensitivity A→B | Specificity A→B | BA A→B | AUROC A→B |
|---|---|---|---|---|---|---|---|
| 100 | 8263/20 | 13/7/71/8192 | 11/9/15/8248 | 65.00%→55.00% | 99.14%→99.82% | 82.07%→77.41% | 0.992557→0.997894 |
| 103 | 515/0 | 0/0/0/515 | 0/0/0/515 | —→— | 100.00%→100.00% | —→— | —→— |
| 105 | 8120/4733 | 4697/36/144/7976 | 4731/2/87/8033 | 99.24%→99.96% | 98.23%→98.93% | 98.73%→99.44% | 0.996844→0.997844 |
| 113 | 246/2 | 2/0/4/242 | 2/0/2/244 | 100.00%→100.00% | 98.37%→99.19% | 99.19%→99.59% | 1→1 |
| 114 | 274/82 | 56/26/0/274 | 81/1/0/274 | 68.29%→98.78% | 100.00%→100.00% | 84.15%→99.39% | 0.863005→0.987805 |
| 118 | 175/0 | 0/0/1/174 | 0/0/1/174 | —→— | 99.43%→99.43% | —→— | —→— |
| 123 | 189/0 | 0/0/0/189 | 0/0/0/189 | —→— | 100.00%→100.00% | —→— | —→— |
| 124 | 194/23 | 23/0/71/123 | 23/0/64/130 | 100.00%→100.00% | 63.40%→67.01% | 81.70%→83.51% | 0.99238→0.999328 |
| 125 | 225/0 | 0/0/0/225 | 0/0/0/225 | —→— | 100.00%→100.00% | —→— | —→— |

**100:** C3 misses worsen 7→9 despite usable false alarms falling 71→15. BA worsens 82.07%→77.41%. **105:** misses improve 36→2 and false alarms 144→87. **114:** misses improve 26→1, with zero usable false alarms in both models. **124:** C3 detection stays 23/23, while false alarms improve only 71→64; 64/194 usable windows are still called unreliable.

Among five C3 subjects, sensitivity improves in two, worsens in one and is unchanged in two. Specificity improves in four of nine and never worsens; the rest are unchanged. BA improves in four of five but worsens in 100. The macro sensitivity gain is principally the improvement in 114, offset by deterioration in 100; it is not merely the pooled 105 count. Nevertheless, subject-independent improvement is not established.

## Missingness

A observes `000` (22,987 rows) and `001` (74); B observes `00000` (22,987) and `00100` (74). All new basSQI/kurtosis values are finite, so neither creates additional missingness. Complete patterns span all nine subjects. Template-missing patterns span four subjects: 63 usable rows in 100/105/113 and 11 C3 rows solely in 114. The JSON reports every observed subject × native class × pattern and its errors, including complete patterns.

| Subject | Native class | Template-missing N | A errors | B errors |
|---|---:|---:|---:|
| 100 | C1 | 44 | 44 | 0 |
| 100 | C2 | 13 | 13 | 0 |
| 105 | C1 | 2 | 2 | 0 |
| 105 | C2 | 2 | 2 | 0 |
| 113 | C1 | 1 | 1 | 0 |
| 113 | C2 | 1 | 1 | 0 |
| 114 | C3 | 11 | 11 | 1 |

Template-missing errors fall **74→1**: usable false alarms **63→0**, C3 misses **11→1**. Of the total 179 fewer errors, 73 arise in this stratum; complete-feature errors also fall **286→180**. The held-114 training fold still contains no template-missing C3 subject. Its improvement therefore matters, but a single held-out C3 subject cannot establish robust missingness transport. The remaining miss in 114 is template-missing.

## New feature distributions

Each cell shows **median [p10, p90]**. Both features have N finite equal to the table count and **N missing=0** in every row. Missing native-class cells (e.g. C2/C3 in 125) have no observations and are omitted.

| Subject | Native class | N finite / missing (each feature) | clifford_bas_sqi | kurtosis_sqi |
|---|---|---:|---|---|
| 100 | C1 | 5752/0 | 0.9575 [0.86066, 0.98686] | 21.19 [11.262, 24.499] |
| 100 | C2 | 2511/0 | 0.94807 [0.6478, 0.9882] | 16.5 [4.7932, 23.194] |
| 100 | C3 | 20/0 | 0.90234 [0.83395, 0.95805] | 4.2839 [3.6656, 6.0239] |
| 103 | C1 | 480/0 | 0.82093 [0.595, 0.95291] | 16.555 [7.4377, 22.541] |
| 103 | C2 | 35/0 | 0.93807 [0.40002, 0.96487] | 12.749 [5.6711, 21.909] |
| 105 | C1 | 5243/0 | 0.94356 [0.85327, 0.99064] | 24.571 [16.224, 30.991] |
| 105 | C2 | 2877/0 | 0.95686 [0.75632, 0.99315] | 15.203 [6.3591, 21.809] |
| 105 | C3 | 4733/0 | 0.99975 [0.99961, 0.99985] | 13.443 [12.836, 14.434] |
| 113 | C1 | 186/0 | 0.93378 [0.51241, 0.98791] | 18.992 [4.3491, 26.095] |
| 113 | C2 | 60/0 | 0.68647 [0.18096, 0.95598] | 7.0692 [2.797, 17.52] |
| 113 | C3 | 2/0 | 0.96922 [0.96256, 0.97588] | 23.463 [14.107, 32.819] |
| 114 | C1 | 225/0 | 0.99563 [0.97133, 0.99875] | 23.629 [20.35, 31.461] |
| 114 | C2 | 49/0 | 0.5981 [0.19371, 0.87368] | 5.6443 [2.3425, 12.125] |
| 114 | C3 | 82/0 | 0.99526 [0.946, 0.99714] | 1.922 [1.8559, 2.3531] |
| 118 | C1 | 125/0 | 0.90445 [0.88549, 0.93618] | 26.659 [23.606, 30.163] |
| 118 | C2 | 50/0 | 0.98202 [0.93776, 0.98986] | 21.003 [16.828, 25.293] |
| 123 | C1 | 184/0 | 0.96756 [0.21074, 0.99182] | 17.692 [2.9271, 23.774] |
| 123 | C2 | 5/0 | 0.88187 [0.74828, 0.95209] | 14.78 [9.2243, 20.195] |
| 124 | C1 | 52/0 | 0.81154 [0.59634, 0.98541] | 8.546 [5.9564, 10.146] |
| 124 | C2 | 142/0 | 0.89293 [0.48872, 0.98854] | 6.7823 [4.5559, 8.7788] |
| 124 | C3 | 23/0 | 0.90494 [0.69205, 0.98499] | 4.0908 [2.7819, 8.3] |
| 125 | C1 | 225/0 | 0.7833 [0.43783, 0.96211] | 3.8946 [2.8048, 7.7978] |

basSQI does not show a uniform C3-low pattern: C3 medians are 0.9023 (100), 0.99975 (105), 0.9692 (113; N=2), 0.9953 (114), and 0.9049 (124). In 105, C3 has very little relative baseline power, rather than greater baseline contamination. Several subjects show overlapping class distributions. This feature measures one spectral contamination concept, not QRS usability by itself.

Kurtosis also varies substantially: C3 medians are 4.284, 13.443, 23.463, 1.922 and 4.091 for those same five subjects. The very low 114 C3 values and the different 105 distribution show that a single population-wide separation direction is insufficient. Across development, kurtosis ranges 1.517–714.491; no clipping or transformation was applied. The large tail is one reason the prespecified scaling matters, but no alternative scaling was tried.

## Model-B coefficient stability

Continuous coefficients operate on fold-standardized inputs; missing-flag coefficients remain on 0/1 inputs. Fold-specific coefficients, intercepts and preprocessing are saved for both models. Exact signs are reported without a post hoc zero tolerance. “Flips” counts transitions between nonzero signs in the prespecified fold order 100,103,105,113,114,118,123,124,125; it is order-dependent, not a statistical test. Positive/negative/zero fold counts provide an order-independent description.

| Coefficient | Median | Min | Max | Positive/negative/zero folds | Ordered sign flips |
|---|---:|---:|---:|---|---:|
| spectral_sqi | -1.38964 | -2.33857 | -1.30129 | 0/9/0 | 0 |
| detector_agreement_sqi | 0.152276 | -0.864483 | 0.632545 | 8/1/0 | 1 |
| template_correlation_mean | -4.61436 | -6.70054 | -1.56999 | 0/9/0 | 0 |
| clifford_bas_sqi | 2.9053 | 2.84587 | 3.62178 | 9/0/0 | 0 |
| kurtosis_sqi | 0.0305991 | -0.58013 | 0.983907 | 8/1/0 | 2 |
| spectral_sqi_missing | 0 | 0 | 0 | 0/0/9 | 0 |
| detector_agreement_sqi_missing | 0 | 0 | 0 | 0/0/9 | 0 |
| template_correlation_mean_missing | 4.04841 | -9.48462e-07 | 4.46946 | 8/1/0 | 2 |
| clifford_bas_sqi_missing | 0 | 0 | 0 | 0/0/9 | 0 |
| kurtosis_sqi_missing | 0 | 0 | 0 | 0/0/9 | 0 |

Agreement changes sign in held-100 and kurtosis in held-114. The template-missing indicator is positive in eight folds but approximately zero (−9.48×10⁻⁷) in held-114: its literal sign reversal should not be mistaken for a large negative effect. The other four indicators are identically zero because their features never go missing.

basSQI is **positive toward C3 in all nine multivariable fits** (2.846–3.622 standardized units), despite higher basSQI meaning less baseline contamination. This conditional association cannot be interpreted as a causal effect or universal quality ordering. Stable sign alone does not establish independent robustness, especially with correlated predictors and only five C3 subjects. No feature was removed or model changed.

## Descriptive redundancy

Pairwise-finite Pearson correlations, computed after all fits, between basSQI and:

| Existing feature | N pairs | Pooled development r |
|---|---:|---:|
| baseline_wander_ratio | 23061 | -0.959007 |
| spectral_sqi | 23061 | 0.650473 |
| detector_agreement_sqi | 23061 | -0.055381 |
| template_correlation_mean | 22987 | -0.238759 |

Corresponding correlations for each eight-subject training fold are retained in JSON. The strong inverse correlation with the existing baseline ratio does not make their different frequency definitions equivalent; both naturally share low-frequency power. These are unweighted descriptive correlations, subject to pooled composition, and were not used for feature choice, transformation or a third model.

## Verification, restraint and artifacts

Independent post-fit checks recomputed all 18 preprocessing states using training rows alone, reconstructed all 46,122 saved OOF probabilities exactly, reproduced pooled metrics with sklearn and reconciled macro denominators. Fits converged in 21–46 iterations with no failed/all-missing fold. No fit was repeated for verification. The cache, feature code, prior definition-gate artifacts and all four frozen models retain their hashes.

**MIXED:** useful internal improvements coexist with a worsened C3 subject, a persistent usable false-positive problem and unstable conditional coefficients. No clinical pass threshold was invented. Nine development subjects and five C3-contributing subjects, including one with only two C3 windows, remain a small effective replication sample. Temporal windows are correlated, and the known external failure motivated this hypothesis; it cannot serve as untouched confirmation.

No feature search, hyperparameter tuning, threshold tuning, calibration, validation/test inference, LTSTDB inference/result access, Stage B, deployment or production changes occurred. No final all-development model or deployable artifact was created. The existing baseline ratio, Stage 0 and frozen Stage-A inference were not modified. Any later freeze or evaluation requires a separate authorization; no automatic progression follows this result.

| Frozen model | Unchanged SHA-256 |
|---|---|
| stage7a-qrs-usability-logistic-research.json | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

Artifacts: this report, `step7a3a-stagea-feature-redesign.json`, and `step7a3a-stagea-loso-folds.csv`. Research source: [stage7a3_features.py](../backend/research/stage7a3_features.py), [stage7a3a_experiment.py](../backend/research/stage7a3a_experiment.py); tests: [test_stage7a3_features.py](../backend/tests/test_stage7a3_features.py). Numeric reproduction in a fresh output location uses `python -m research.stage7a3a_experiment` from backend; the runner refuses to overwrite a completed experiment.

Stop after Step 7A.3a.
