# Step 7A.1 — Frozen Stage-A failure-mode analysis

**Decision: obtain additional independently labeled C3 subjects before changing Stage A.** The clearest observed failure is sparse, subject-dependent missingness support: all 11 template-missing development C3 windows belong to subject 114 and are missed by the fold that excludes it. The final model reverses that behavior and calls all 347 scored template-missing test usable windows unreliable. Subject-specific feature distributions and unstable coefficients also matter. A single threshold explanation, a marginal-range OOD explanation, and a transition-label explanation do not account for the full pattern.

This is an analysis of the original frozen 0.5 threshold. No model was fitted, recalibrated, retuned, replaced or deployed. Stage 0, Stage B, application runtime and UI were not modified. The original development/validation/test roles remain intact; this analysis has inspected test outcomes, so they must not become a new tuning set.

## 1. Sources, definitions and exact cohorts

Reused [Step-7A predictions and nine LOSO fit states](../backend/research/results/step7a-qrs-usability-results.json), [frozen final model](../backend/research/models/stage7a-qrs-usability-logistic-research.json), [cached SQIs](../backend/research/models/butqdb-sqi-v2-research.features.csv), [Step-7A report](step7a-qrs-usability-baseline.md), and [Step-6 feature/dependency evidence](../backend/research/reports/step6-retraining-design-report.md). All 31,557 cached row IDs, subjects, recordings, sample bounds and native classes were matched exactly to the saved predictions. No random sampling was used.

Positive is native C3 (QRS unreliable); negative is native C1/C2 (QRS usable). **FN** means false-usable C3; **FP** means false-unreliable C1/C2. TP/TN are the matched correct classes. Abstentions are separate. There are 810 unique rows in the four requested error cohorts A/C/D/F; this does not include every development FP. The machine-readable analysis includes every requested error row, its actual model ID, three raw features, six contributions, intercept, probability, margin, support indicators and C3 transition metadata. Correct cohorts remain complete.

| Cohort | N | Subjects |
| --- | --- | --- |
| A: development FN | 62 | 100: 6, 105: 36, 114: 20 |
| B: development TP | 4798 | 100: 14, 105: 4697, 113: 2, 114: 62, 124: 23 |
| C: 124 FP | 73 | 124: 73 |
| 124 TN | 121 | 124: 121 |
| D: 111 test FN | 23 | 111: 23 |
| E: 111 test TP | 220 | 111: 220 |
| F: test FP | 652 | 104: 23, 111: 629 |
| Test TN | 7001 | 104: 172, 111: 6667, 115: 162 |

| Partition | Subject | C3 FN | Usable FP | C1 FP | C2 FP | Abstentions |
| --- | --- | --- | --- | --- | --- | --- |
| development_oof | 100 | 6 | 70 | 44 | 26 | 0 |
| development_oof | 103 | 0 | 0 | 0 | 0 | 0 |
| development_oof | 105 | 36 | 149 | 2 | 147 | 0 |
| development_oof | 113 | 0 | 4 | 1 | 3 | 0 |
| development_oof | 114 | 20 | 0 | 0 | 0 | 0 |
| development_oof | 118 | 0 | 1 | 0 | 1 | 0 |
| development_oof | 123 | 0 | 0 | 0 | 0 | 0 |
| development_oof | 124 | 0 | 73 | 2 | 71 | 0 |
| development_oof | 125 | 0 | 0 | 0 | 0 | 0 |
| validation | 121 | 0 | 0 | 0 | 0 | 0 |
| validation | 122 | 0 | 1 | 0 | 1 | 0 |
| validation | 126 | 0 | 4 | 4 | 0 | 0 |
| test | 104 | 0 | 23 | 0 | 23 | 0 |
| test | 111 | 23 | 629 | 7 | 622 | 2 |
| test | 115 | 0 | 0 | 0 | 0 | 0 |

Development has 62/4,860 C3 misses; test has 23/243 scored C3 misses plus one C3 abstention among 244 native C3. Subject 111 supplies all test C3. Subject 124 has 73/194 usable windows falsely called unreliable, with all 23 C3 correctly called unreliable. Test FPs comprise 7 C1 and 645 C2 windows; 629/652 are subject 111. Validation has zero C3 misses and five FPs.

## 2. Retained-feature distributions

S = `spectral_sqi`; A = `detector_agreement_sqi`; T = `template_correlation_mean`. Statistics below describe finite **raw cached** values, before imputation. N includes missing values; M is missing count. IQR is q75−q25. The JSON additionally includes q25/q75 and p01/p05/p95/p99. No other SQIs were analyzed as predictors.

| Cohort | Feature | N | M | Median | IQR | p10 | p90 | Min | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 100 FN | S | 6 | 0 | 0.431517 | 0.123522 | 0.372968 | 0.533672 | 0.369606 | 0.546433 |
| 100 FN | A | 6 | 0 | 0.97619 | 0.0771222 | 0.906522 | 1 | 0.9 | 1 |
| 100 FN | T | 6 | 0 | 0.555202 | 0.0478126 | 0.536441 | 0.613341 | 0.535437 | 0.628984 |
| 100 TP | S | 14 | 0 | 0.379385 | 0.057784 | 0.324672 | 0.437684 | 0.302006 | 0.444296 |
| 100 TP | A | 14 | 0 | 0.800395 | 0.104167 | 0.670455 | 0.887143 | 0.625 | 0.944444 |
| 100 TP | T | 14 | 0 | 0.440946 | 0.201176 | 0.252713 | 0.542811 | 0.233364 | 0.571444 |
| 114 FN | S | 20 | 0 | 0.0133247 | 0.00352285 | 0.0114926 | 0.0196817 | 0.0102125 | 0.252585 |
| 114 FN | A | 20 | 0 | 0.0768116 | 0.575123 | 0 | 0.656462 | 0 | 0.68 |
| 114 FN | T | 20 | 11 | 0.584018 | 0.156091 | 0.527137 | 0.740335 | 0.515958 | 0.743564 |
| 114 TP | S | 62 | 0 | 0.014676 | 0.00588325 | 0.0109636 | 0.0316248 | 0.00387805 | 0.463279 |
| 114 TP | A | 62 | 0 | 0.519259 | 0.141967 | 0.38544 | 0.676344 | 0.0952381 | 0.785714 |
| 114 TP | T | 62 | 0 | 0.283415 | 0.147806 | 0.153933 | 0.456803 | 0.107605 | 0.548894 |
| D: 111 test FN | S | 23 | 0 | 0.111522 | 0.172911 | 0.0371979 | 0.337991 | 0.0183971 | 0.434475 |
| D: 111 test FN | A | 23 | 0 | 0.444444 | 0.334249 | 0.3 | 0.772222 | 0.2 | 0.8 |
| D: 111 test FN | T | 23 | 0 | 0.776085 | 0.0724636 | 0.704924 | 0.873066 | 0.680316 | 0.977811 |
| E: 111 test TP | S | 220 | 0 | 0.12679 | 0.155575 | 0.0292271 | 0.297572 | 0.00274132 | 0.442906 |
| E: 111 test TP | A | 220 | 0 | 0.470588 | 0.313725 | 0.142857 | 0.733684 | 0 | 1 |
| E: 111 test TP | T | 220 | 29 | 0.426246 | 0.23641 | 0.215143 | 0.647908 | 0.080315 | 0.714705 |
| C: 124 FP | S | 73 | 0 | 0.313972 | 0.289456 | 0.127728 | 0.525546 | 0.033427 | 0.568357 |
| C: 124 FP | A | 73 | 0 | 0.904762 | 0.222222 | 0.594466 | 1 | 0.409091 | 1 |
| C: 124 FP | T | 73 | 0 | 0.542036 | 0.176211 | 0.386638 | 0.656697 | 0.323103 | 0.749959 |
| 124 TN | S | 121 | 0 | 0.493484 | 0.097193 | 0.319113 | 0.540284 | 0.0711709 | 0.609568 |
| 124 TN | A | 121 | 0 | 0.947368 | 0.105263 | 0.764706 | 1 | 0.478261 | 1 |
| 124 TN | T | 121 | 0 | 0.90459 | 0.166118 | 0.753676 | 0.991673 | 0.690838 | 0.995373 |
| A: development FN | S | 62 | 0 | 0.433738 | 0.428544 | 0.0125179 | 0.462336 | 0.0102125 | 0.546433 |
| A: development FN | A | 62 | 0 | 0.615275 | 0.181843 | 0 | 0.788793 | 0 | 1 |
| A: development FN | T | 62 | 11 | 0.686825 | 0.0391076 | 0.56045 | 0.720756 | 0.515958 | 0.744861 |
| B: development TP | S | 4798 | 0 | 0.446194 | 0.018966 | 0.427533 | 0.464028 | 0.00164345 | 0.508649 |
| B: development TP | A | 4798 | 0 | 0.636364 | 0.108471 | 0.529412 | 0.735294 | 0.0952381 | 1 |
| B: development TP | T | 4798 | 0 | 0.328437 | 0.181606 | 0.152684 | 0.500156 | 0.0348744 | 0.663717 |
| F: test FP | S | 652 | 0 | 0.0447305 | 0.20792 | 0.00765676 | 0.367815 | 0.00100427 | 0.502357 |
| F: test FP | A | 652 | 0 | 0.184659 | 0.611111 | 0 | 0.85 | 0 | 1 |
| F: test FP | T | 652 | 347 | 0.576594 | 0.148651 | 0.40131 | 0.678713 | 0.157243 | 0.746964 |
| Test TN | S | 7001 | 0 | 0.414355 | 0.236686 | 0.120038 | 0.576877 | 0.00777479 | 0.675415 |
| Test TN | A | 7001 | 0 | 0.666667 | 0.366667 | 0.454545 | 1 | 0.166667 | 1 |
| Test TN | T | 7001 | 0 | 0.991409 | 0.0572472 | 0.866 | 0.998907 | 0.619005 | 0.999735 |
| 105 FN | S | 36 | 0 | 0.442781 | 0.0137761 | 0.425485 | 0.462847 | 0.419501 | 0.476976 |
| 105 FN | A | 36 | 0 | 0.636364 | 0.0996196 | 0.5625 | 0.721444 | 0.354839 | 0.793103 |
| 105 FN | T | 36 | 0 | 0.690618 | 0.0222082 | 0.670457 | 0.718377 | 0.658925 | 0.744861 |
| 105 TP | S | 4697 | 0 | 0.446562 | 0.0183934 | 0.429026 | 0.464104 | 0.00164345 | 0.498048 |
| 105 TP | A | 4697 | 0 | 0.636364 | 0.104167 | 0.529412 | 0.733333 | 0.3125 | 0.925926 |
| 105 TP | T | 4697 | 0 | 0.329663 | 0.181943 | 0.151991 | 0.501586 | 0.0348744 | 0.663717 |

The primary contrasts are 100 FN/TP, 114 FN/TP, 111 test FN/TP, 124 FP/TN, pooled development FN/TP, and pooled test FP/TN. Subject 105 FN/TP is an additional required dominance check. Pooled development comparisons mix different LOSO models and are dominated by subject 105 in the correct-C3 group; the subject-specific contrasts carry more explanatory weight.

## 3. Frozen contributions and margins

For each scored row, z = intercept + Σ(beta × transformed feature), and p = sigmoid(z). Development explanations use that subject's saved LOSO model, while validation/test explanations use the frozen final model. Numeric missing values use that exact model's training medians; missing indicators are appended unchanged. The largest reconstructed-probability discrepancy was **9.44×10⁻¹⁶** across all 31,555 scored windows.

Negative contributions push toward usable; positive contributions push toward unreliable. These are algebraic contributions in the frozen coordinate system, not causal effects or standalone feature importance. Medians of individual terms do not necessarily sum to the median total logit. Feature ranking below uses absolute median contribution and excludes the separately reported intercept. Missing S/A indicator contributions are identically zero for these cohorts.

| Cohort | z median | p median | Intercept | S | A | T | M_S | M_A | M_T | Feature rank |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 100 FN | -1.78669 | 0.144629 | 16.0263 | -1.18918 | -8.0739 | -8.35297 | 0 | 0 | 0 | T > A > S |
| 100 TP | 1.61736 | 0.831917 | 16.0263 | -1.04552 | -6.61993 | -6.634 | 0 | 0 | 0 | T > A > S |
| 114 FN | -7.56204 | 0.000636569 | 9.45504 | 0.0759138 | -0.0496884 | -17.7461 | 0 | 0 | -0.00715687 | T > S > A > M_T |
| 114 TP | 4.1515 | 0.984502 | 9.45504 | 0.0836122 | -0.335902 | -5.06419 | 0 | 0 | 0 | T > A > S |
| D: 111 test FN | -0.661037 | 0.340507 | 12.35 | -0.100747 | -1.15347 | -11.8979 | 0 | 0 | 0 | T > A > S |
| E: 111 test TP | 3.94094 | 0.98094 | 12.35 | -0.11454 | -1.22133 | -6.85994 | 0 | 0 | 0 | T > A > S |
| C: 124 FP | 3.563 | 0.972428 | 16.6607 | -1.23573 | -0.775875 | -10.9641 | 0 | 0 | 0 | T > S > A |
| 124 TN | -4.19631 | 0.0148279 | 16.6607 | -1.94225 | -0.812412 | -18.2977 | 0 | 0 | 0 | T > S > A |
| A: development FN | -0.523511 | 0.37204 | 11.2662 | -0.783825 | -1.07104 | -9.72154 | 0 | 0 | 0 | T > A > S |
| B: development TP | 4.68627 | 0.990863 | 11.2662 | -0.802153 | -1.14791 | -4.62376 | 0 | 0 | 0 | T > A > S |
| F: test FP | 2.54124 | 0.926983 | 12.35 | -0.0404088 | -0.479249 | -15.2268 | 0 | 0 | 5.44452 | T > M_T > A > S |
| Test TN | -4.68619 | 0.00913745 | 12.35 | -0.374322 | -1.73021 | -15.199 | 0 | 0 | 0 | T > A > S |
| 105 FN | -0.305069 | 0.42432 | 11.2662 | -0.79564 | -1.14791 | -9.66566 | 0 | 0 | 0 | T > A > S |
| 105 TP | 4.69066 | 0.990903 | 11.2662 | -0.802435 | -1.14791 | -4.61385 | 0 | 0 | 0 | T > A > S |

**Subject 100, six C3 misses:** template and detector agreement both push strongly toward usable (median contributions −8.353 and −8.074). Agreement is unusually high for C3: median 0.976 versus 0.800 in correct C3. Relative to correct C3, template and agreement contributions change by −1.719 and −1.454; spectral changes only −0.144. The positive intercept +16.026 cannot offset their combined effect. This is stronger than a mere rounding-level boundary problem.

**Subject 105, 36 C3 misses:** observed template correlation is higher than in correct C3 (0.691 versus 0.330), lowering its median contribution by 5.052 logit units. Agreement medians are identical; spectral contribution changes only +0.007. These are predominantly the closest-to-boundary C3 errors in development.

**Subject 114, 20 C3 misses:** 11 missing-template rows receive a high imputed template value, yielding a −17.746 template contribution, while the missing indicator contributes −0.007 and the intercept is +9.455. Their median p is 0.000267. The other nine misses have an observed-template median of 0.584, a median template contribution of −10.436, and median p 0.227. Spectral's positive coefficient makes the very low spectral values add almost no positive evidence; agreement also supplies little contribution in the missing subgroup. Removing 114 changes both numeric associations and the available missingness/label support.

**Subject 111, 23 C3 misses:** all three features are present. Template correlation is 0.776 versus 0.426 in correct C3; its median contribution is −11.898 versus −6.860. This approximately −5.038 contrast dominates the much smaller spectral (+0.014) and agreement (+0.068) differences. The latter two contrasts actually move toward unreliable relative to correct C3. The intercept +12.350 supplies the principal positive contribution.

**Subject 124, 73 usable FPs:** lower observed template correlation (0.542 versus 0.905 in TNs) weakens the negative template contribution by +7.334; lower spectral contributes another +0.707, and agreement only +0.037. The +16.661 intercept then dominates. Absolute numeric feature terms remain negative; the failure comes from insufficient opposing evidence, not a positive template coefficient. These windows are overwhelmingly C2 (71/73).

**Test, 652 usable FPs:** separate the 347 template-missing rows from the 305 complete rows. Missing rows have median contributions S −0.014, A 0, imputed T −15.227, missing-T +5.445, intercept +12.350, giving median z +2.552 and p 0.928. Complete FPs have observed T median 0.577, contribution −8.840 and median p 0.801. A pooled T-contribution median near −15.227 hides this distinction; missingness stratification is essential.

| Error cohort | Min | p10 | q25 | Median | q75 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A: development FN | 0.032261 | 0.121388 | 0.265417 | 0.523511 | 2.37766 | 8.2263 | 8.27767 |
| 100 FN | 0.540392 | 0.813602 | 1.22125 | 1.78669 | 2.1961 | 2.50233 | 2.72612 |
| 105 FN | 0.0413934 | 0.0959073 | 0.176972 | 0.305069 | 0.494976 | 0.689585 | 1.38486 |
| 114 FN | 0.032261 | 0.846749 | 2.11454 | 7.56204 | 8.22931 | 8.24222 | 8.27767 |
| D: 111 test FN | 0.00135632 | 0.137784 | 0.379219 | 0.661037 | 1.74493 | 2.53934 | 4.25521 |
| C: 124 FP | 0.036011 | 1.03549 | 1.93172 | 3.563 | 5.92124 | 7.48848 | 8.53851 |
| F: test FP | 0.00521235 | 0.605842 | 1.51414 | 2.54124 | 2.56024 | 2.99424 | 8.2666 |

Distance is |z| from the fixed z=0 boundary. The table uses descriptive quantiles only. Subject 105 is comparatively barely wrong (median |z| 0.305); subject 111 mixes near-boundary and more decisive misses (range 0.001–4.255). Subject 100 is more firmly wrong (median 1.787), and subject 114's missing subgroup is extremely far wrong (median 8.229). Subject 124 and test FPs also have large median margins (3.563 and 2.541). “Confidently wrong” here refers to model scores, not calibrated certainty. No deployment cutoff, threshold search or threshold change was introduced; these opposing failure directions do not justify a global threshold remedy.

## 4. Subject and acquisition differences

Cells show median [q25, q75], followed by missing count where nonzero. Native class distributions include abstentions rather than conditioning on successful model scoring.

| Subject | Target | N | S median [q25,q75] | A median [q25,q75] | T median [q25,q75] |
| --- | --- | --- | --- | --- | --- |
| 100 | usable | 8263 | 0.604453 [0.544417, 0.650905] | 1 [0.857143, 1] | 0.99641 [0.983904, 0.998189]; M=57 |
| 100 | c3 | 20 | 0.383118 [0.361191, 0.4336] | 0.857143 [0.761905, 0.920894] | 0.483412 [0.368612, 0.552577] |
| 105 | usable | 8120 | 0.535124 [0.493618, 0.578209] | 0.888889 [0.666667, 1] | 0.99762 [0.981772, 0.999155]; M=4 |
| 105 | c3 | 4733 | 0.446533 [0.437217, 0.455656] | 0.636364 [0.583333, 0.6875] | 0.33112 [0.237132, 0.420626] |
| 113 | usable | 246 | 0.582941 [0.422226, 0.630196] | 1 [0.910985, 1] | 0.997276 [0.978963, 0.999043]; M=2 |
| 113 | c3 | 2 | 0.35748 [0.349622, 0.365338] | 0.660256 [0.657051, 0.663462] | 0.400806 [0.399362, 0.40225] |
| 114 | usable | 274 | 0.522137 [0.492305, 0.589332] | 1 [1, 1] | 0.998599 [0.996499, 0.998895] |
| 114 | c3 | 82 | 0.0142727 [0.0123528, 0.0182481] | 0.517241 [0.4225, 0.590996] | 0.300721 [0.228413, 0.427885]; M=11 |
| 124 | usable | 194 | 0.464873 [0.315257, 0.513834] | 0.941176 [0.846154, 1] | 0.801999 [0.60195, 0.95126] |
| 124 | c3 | 23 | 0.248435 [0.218333, 0.269429] | 0.75 [0.690476, 0.789474] | 0.255603 [0.22244, 0.298533] |
| 111 | usable | 7297 | 0.397203 [0.195231, 0.469528] | 0.636364 [0.5, 0.888889]; M=1 | 0.988301 [0.928918, 0.998108]; M=344 |
| 111 | c3 | 244 | 0.125335 [0.0614186, 0.218634] | 0.470588 [0.333333, 0.647059]; M=1 | 0.445269 [0.331046, 0.60552]; M=30 |

Compared with subject 105 C3, subject 100 has higher agreement/template medians (0.857/0.483 versus 0.636/0.331). Subject 114 C3 has drastically lower spectral SQI (0.014 versus 0.447), with 11 missing templates. Subject 124 C3 spectral/template medians are 0.248/0.256; subject 111 C3 spectral/agreement/template medians are 0.125/0.471/0.445. Subject 124's usable template median is only 0.802 versus subject 105's 0.998; subject 111 usable spectral/agreement also shift downward. Thus both target classes change, not just C3 prevalence.

There is **partial marginal feature overlap**, not proof that the complete three-dimensional representation is inseparable. Subject 100's FN agreement IQR overlaps its usable IQR; subject 111's FN spectral and agreement IQRs overlap its usable IQRs. Their observed-template FN IQRs do not overlap their same-subject usable central IQRs. Subject 114's finite FN IQRs do not overlap the usable central IQRs at all. The fixed linear mapping and its training support therefore also matter. Quantile overlap neither establishes nor excludes overlap in distribution tails or joint space.

Reused headers show 1,000 Hz, format 16, and uV for these recordings. Gains differ for 100/124, but 105/114/111 share the same recorded gain. This supports caution about acquisition diversity; it does **not** establish device gain, rhythm, physiology or a particular artifact as the cause. Dimensionless SQIs do not remove all subject/acquisition dependence. No waveform was reviewed or diagnosis inferred.

## 5. Relevant training support and missingness

Every error was compared with finite raw min/max and p01/p05/p95/p99 from its actual training subjects. These are unweighted empirical support descriptions; they do not change the frozen class-and-subject training weights. Quantile-tail counts count finite values only. Missing values are reported separately, never asserted to be inside support.

| Cohort | Any exceedance | No exceedance | Complete inside | Outside p01-p99 S/A/T | Outside p05-p95 S/A/T |
| --- | --- | --- | --- | --- | --- |
| 100 FN | 0 | 6 | 6 | 0 / 0 / 0 | 0 / 0 / 0 |
| 100 TP | 0 | 14 | 14 | 0 / 0 / 0 | 2 / 0 / 0 |
| 114 FN | 0 | 20 | 9 | 19 / 11 / 0 | 20 / 11 / 0 |
| 114 TP | 0 | 62 | 62 | 60 / 14 / 0 | 61 / 20 / 19 |
| D: 111 test FN | 0 | 23 | 23 | 10 / 10 / 0 | 20 / 12 / 0 |
| E: 111 test TP | 0 | 220 | 191 | 85 / 84 / 3 | 202 / 115 / 25 |
| C: 124 FP | 0 | 73 | 73 | 3 / 2 / 0 | 40 / 2 / 0 |
| 124 TN | 0 | 121 | 121 | 1 / 0 / 0 | 13 / 1 / 0 |
| A: development FN | 0 | 62 | 51 | 19 / 12 / 0 | 20 / 14 / 36 |
| B: development TP | 259 | 4539 | 4539 | 62 / 19 / 3367 | 86 / 222 / 4723 |
| F: test FP | 2 | 650 | 305 | 398 / 403 / 0 | 533 / 421 / 7 |
| Test TN | 0 | 7001 | 7001 | 493 / 447 / 4 | 2338 / 924 / 62 |
| 105 FN | 0 | 36 | 36 | 0 / 1 / 0 | 0 / 3 / 36 |
| 105 TP | 259 | 4438 | 4438 | 2 / 5 / 3367 | 4 / 202 / 4697 |

**No C3 miss and no subject-124 FP exceeds a training min/max.** Only two of 652 test FPs fall below the spectral training minimum; both have missing templates. Across the 810 requested error rows, 2 have any exceedance and 808 have none; 452 have all three features present and inside range. Range exceedances also occur in 259 correctly classified development C3 windows (all subject 105), undermining a simple range-based rejection explanation.

Tails still show distribution shift: 19/20 subject-114 misses have spectral outside training p01–p99; 10/23 subject-111 misses do so for spectral and 10/23 for agreement. Test FPs have 398 spectral and 403 agreement values outside p01–p99. **Inside marginal training ranges does not prove in-distribution behavior, joint support, or class-conditional support.** No automatic OOD gate was created.

| Cohort | 000 | 001 | Other patterns |
| --- | --- | --- | --- |
| 100 FN | 6 | 0 | none |
| 100 TP | 14 | 0 | none |
| 114 FN | 9 | 11 | none |
| 114 TP | 62 | 0 | none |
| D: 111 test FN | 23 | 0 | none |
| E: 111 test TP | 191 | 29 | none |
| C: 124 FP | 73 | 0 | none |
| 124 TN | 121 | 0 | none |
| A: development FN | 51 | 11 | none |
| B: development TP | 4798 | 0 | none |
| F: test FP | 305 | 347 | none |
| Test TN | 7001 | 0 | none |
| 105 FN | 36 | 0 | none |
| 105 TP | 4697 | 0 | none |

Of 62 development C3 misses, 51 are complete and 11 have template missing; none has detector or spectral missing. All 4,798 correct development C3 are complete. All 11 template-missing development C3 belong to 114 and all are missed; complete development C3 have 51/4,849 misses. Among subject 114 alone, the contrast is 11/11 missing versus 9/71 complete C3 misses. This is a strong descriptive association in **one subject**, not independent replication.

All 23 scored test C3 misses are complete. The 29 scored template-missing test C3 are correctly classified. Conversely, all 347 scored template-missing test usable windows are FPs, compared with 305/7,306 complete usable windows. Those missing FPs comprise 343 subject-111 and four subject-104 windows. Missingness therefore has opposite error consequences across folds/subjects and must not be equated with C3.

| Training model | 001 usable N | 001 C3 N | 001 usable weighted mass | 001 C3 weighted mass | C3 subjects |
| --- | --- | --- | --- | --- | --- |
| loso:100 | 6 | 11 | 7.96413 | 247.802 | 114: 11 |
| loso:103 | 63 | 11 | 21.8709 | 302.446 | 114: 11 |
| loso:105 | 59 | 11 | 9.58806 | 171.171 | 114: 11 |
| loso:113 | 61 | 11 | 10.5379 | 382.535 | 114: 11 |
| loso:114 | 63 | 0 | 22.0251 | 0 | none |
| loso:118 | 63 | 11 | 22.2007 | 307.007 | 114: 11 |
| loso:123 | 63 | 11 | 22.1871 | 306.82 | 114: 11 |
| loso:124 | 63 | 11 | 22.16 | 383.055 | 114: 11 |
| loso:125 | 63 | 11 | 22.1522 | 306.337 | 114: 11 |
| final | 63 | 11 | 19.8849 | 309.355 | 114: 11 |

In the final training data, 63 template-missing usable windows outweigh 11 C3 windows in raw count, but their saved weighted masses are 19.885 versus 309.355: **93.96% of the total template-missing weight belongs to C3 from subject 114**. Excluding 114 leaves 63 usable and zero C3 examples of this pattern; excluding 100 leaves just six usable and 11 C3. Thus a pattern can be globally “seen” while the held-out subject's pattern/target relationship is unsupported. This evidence explains the unstable missing-indicator behavior without claiming that its coefficient is solely determined by one marginal proportion.

The two existing subject-111 `011` abstentions remain unchanged: C2 at samples [25,310,000, 25,320,000), and C3 at [90,630,000, 90,640,000), both in recording 111001. Stage 0 marked both available; Stage A abstained for `unseen_missingness_pattern`. No probabilities, new labels or reinterpretations were assigned.

## 6. Temporal concentration and native class boundaries

Runs require exact adjacency of saved 10-second windows within the same recording. Correct, ineligible or absent windows break a run; recording boundaries are never bridged. Seconds below are elapsed recording time, not wall-clock time.

| C3 error subject | Windows | Runs | Isolated runs | Longest run (windows) | Median run (windows) | Three largest runs: elapsed seconds (windows) |
| --- | --- | --- | --- | --- | --- | --- |
| 100 | 6 | 5 | 4 | 2 | 1 | 68130-68150 (2); 68160-68170 (1); 74330-74340 (1) |
| 114 | 20 | 10 | 6 | 6 | 1 | 12340-12400 (6); 11850-11880 (3); 12220-12250 (3) |
| 111 | 23 | 18 | 14 | 3 | 1 | 51320-51350 (3); 27620-27640 (2); 27810-27830 (2) |
| 105 | 36 | 36 | 36 | 1 | 1 | 4020-4030 (1); 4060-4070 (1); 4230-4240 (1) |

Subject 100's six misses lie in two short intervals: 68,130–68,170 s (three misses) and 74,330–74,410 s (three). All 20 subject-114 misses lie within 11,750–12,400 s, with a longest 60-second run. Subject 111 has 18 runs distributed across 26,880–51,410 s: seven misses around 26,880–27,850 s, five around 41,260–41,870 s, five around 49,320–49,760 s, five around 51,270–51,410 s, plus one at 34,010–34,020 s. Short runs do not make the windows independent subjects or independent acquisition episodes. Subject 105's 36 misses are all isolated native windows within one subject.

Read seven small existing `_ANN.csv` members plus the archive checksum manifest (all annotation checksums verified); no ECG data member was decoded. The fourth supplied consensus stream was retained verbatim. For a C3 run adjoining C1/C2, “grid-adjacent” means its first/last fully eligible 10-second window. A transition may fall within the neighboring discarded mixed window. Literal sample-boundary touch is counted separately; class-0 and record-end edges are excluded. This avoids calling every homogeneous window far from a boundary merely because the mixed window was excluded.

| C3 cohort | N | Grid-adjacent | Adjacent % | Literal touch | Median nearest C1/C2 transition (s) |
| --- | --- | --- | --- | --- | --- |
| 100 FN | 6 | 1 | 16.6667 | 0 | 19.771 |
| 100 TP | 14 | 3 | 21.4286 | 0 | 28.152 |
| 114 FN | 20 | 0 | 0 | 0 | 219.101 |
| 114 TP | 62 | 2 | 3.22581 | 0 | 384.101 |
| D: 111 test FN | 23 | 5 | 21.7391 | 0 | 26.292 |
| E: 111 test TP | 220 | 76 | 34.5455 | 0 | 22.383 |
| 105 FN | 36 | 0 | 0 | 0 | 25253.5 |
| 105 TP | 4697 | 2 | 0.0425804 | 0 | 23643.5 |
| A: development FN | 62 | 1 | 1.6129 | 0 | 11918.5 |
| B: development TP | 4798 | 21 | 0.437682 | 0 | 23128.5 |

There is no consistent subject-matched enrichment: 100 has 1/6 adjacent misses versus 3/14 correct C3; 114 has 0/20 versus 2/62; 111 has 5/23 versus 76/220. Pooled development gives 1/62 versus 21/4,798, but that comparison is confounded by thousands of subject-105 correct windows (only 2/4,697 adjacent). No FN literally touches a C1/C2 sample boundary. The six adjacent misses across development/test remain C3; proximity does not establish annotation error. Transition ambiguity is a weak explanation for these failures, while non-transition label/target ambiguity remains untested.

## 7. Saved LOSO coefficient stability and subject-105 support

| Held out | S | A | T | M_S | M_A | M_T | Intercept | Coefficient norm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | -2.75582 | -8.27083 | -15.0449 | 0 | 0 | 2.28243 | 16.0263 | 17.5374 |
| 103 | -0.811756 | -2.66847 | -15.0359 | 0 | 0 | 5.29432 | 12.1047 | 16.183 |
| 105 | -1.79692 | -1.80385 | -13.9957 | 0 | 0 | 5.20304 | 11.2662 | 15.147 |
| 113 | -1.02013 | -2.26936 | -14.8759 | 0 | 0 | 6.06613 | 11.9127 | 16.2567 |
| 114 | 5.69722 | -0.646886 | -17.8685 | 0 | 0 | -0.00715687 | 9.45504 | 18.7659 |
| 118 | 0.0151251 | -3.56556 | -14.7986 | 0 | 0 | 4.7523 | 12.4287 | 15.9467 |
| 123 | -0.760985 | -2.69169 | -15.0779 | 0 | 0 | 5.32378 | 12.1219 | 16.233 |
| 124 | -3.9358 | -0.857546 | -20.2276 | 0 | 0 | 6.21204 | 16.6607 | 21.54 |
| 125 | -0.791798 | -2.59987 | -15.1505 | 0 | 0 | 5.41728 | 12.0983 | 16.3178 |

| Term | Median | Min | Max | Negative / zero / positive |
| --- | --- | --- | --- | --- |
| S | -0.811756 | -3.9358 | 5.69722 | 7 / 0 / 2 |
| A | -2.59987 | -8.27083 | -0.646886 | 9 / 0 / 0 |
| T | -15.0449 | -20.2276 | -13.9957 | 9 / 0 / 0 |
| M_S | 0 | 0 | 0 | 0 / 9 / 0 |
| M_A | 0 | 0 | 0 | 0 / 9 / 0 |
| M_T | 5.29432 | -0.00715687 | 6.21204 | 1 / 0 / 8 |

Template and agreement remain negative in all nine folds, but magnitudes vary. Spectral flips positive when holding out 114 (+5.697) or 118 (+0.015). The missing-template coefficient ranges from −0.007 (held 114) to +6.212 (held 124); its support is sparse and concentrated. Missing spectral/agreement coefficients are always zero because those missing patterns never occur in training, not because those forms of evidence have been demonstrated irrelevant.

Holding out 100 makes agreement −8.271, versus an other-fold median −2.435. Holding out 124 produces the largest coefficient-vector norm (21.540) and the most negative template coefficient (−20.228). Holding out 105 gives spectral −1.797, agreement −1.804, template −13.996 and missing-template +5.203. Compared with the other eight folds, these differ by approximately −0.995, +0.830, +1.066 and −0.106, respectively. Excluding 105 changes magnitudes but does not uniquely drive the largest instability or a template/agreement sign reversal. These are comparisons of saved fits, not causal deletion effects or new experiments.

| C3 subject | Raw C3 | Raw C3 share % | Weighted C3 mass | Weighted C3 share % | Weight per C3 window |
| --- | --- | --- | --- | --- | --- |
| 100 | 20 | 0.411523 | 2306.1 | 20 | 115.305 |
| 105 | 4733 | 97.3868 | 2306.1 | 20 | 0.487239 |
| 113 | 2 | 0.0411523 | 2306.1 | 20 | 1153.05 |
| 114 | 82 | 1.68724 | 2306.1 | 20 | 28.1232 |
| 124 | 23 | 0.473251 | 2306.1 | 20 | 100.265 |

Subject 105 supplies **97.3868% of raw development C3 but 20% of weighted C3 mass**. The same 20% goes to each of five C3 subjects, including subject 113's two windows. Each C3-contributing subject has 15.5556% of total fit weight when its usable class is included. Weighting substantially removes 105's numerical loss dominance but cannot create biological/phenotypic diversity. There are only five independent development C3 subjects, and template-missing C3 comes from only one.

The saved fold excluding 105 correctly identifies 4,697/4,733 of its C3 (99.2394% sensitivity), with 36 misses and 149 usable FPs; its AUROC is 0.9967. This argues against needing 105's own thousands of C3 windows to recognize its typical phenotype. The C3-only Kish weighted sample size is 41.262 windows; the whole fit value is 162.522. These are weight-concentration diagnostics, **not** counts of independent subjects or serial-correlation-adjusted sample sizes.

## 8. Probability interpretation and fixed calibration bins

No calibration was fitted or corrected. Probability statistics exclude abstentions while retaining their counts. Existing fixed bins are reused exactly; bin endpoints are [lower, upper), with 1 included in the last bin.

| Partition | Target | Scored | Abstain | Min | p10 | q25 | Median | q75 | p90 | p95 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| development_oof | usable | 18201 | 0 | 9.52602e-05 | 0.000128596 | 0.000302174 | 0.00413599 | 0.0087067 | 0.0129159 | 0.0399984 | 0.999804 |
| development_oof | c3 | 4860 | 0 | 0.000254064 | 0.897328 | 0.967394 | 0.990572 | 0.997542 | 0.999272 | 0.999635 | 0.999995 |
| validation | usable | 478 | 0 | 0.00218992 | 0.00226846 | 0.00233886 | 0.00291215 | 0.0086625 | 0.0180076 | 0.0433744 | 0.844041 |
| validation | c3 | 120 | 0 | 0.999201 | 0.999589 | 0.999676 | 0.99974 | 0.999801 | 0.999833 | 0.99986 | 0.999893 |
| test | usable | 7653 | 1 | 0.00219606 | 0.00396477 | 0.00650717 | 0.00942847 | 0.0177718 | 0.30793 | 0.920193 | 0.999743 |
| test | c3 | 243 | 1 | 0.0139916 | 0.54806 | 0.84226 | 0.973668 | 0.995752 | 0.999319 | 0.99968 | 0.999903 |
| test | C1 | 3369 | 0 | 0.00219606 | 0.00312049 | 0.00526554 | 0.00842941 | 0.00966495 | 0.0109486 | 0.0117191 | 0.927604 |
| test | C2 | 4284 | 1 | 0.00227441 | 0.00503886 | 0.00733936 | 0.0142908 | 0.0957102 | 0.888635 | 0.928014 | 0.999743 |

| Partition | Bin | N | Usable | C3 | Mean p | Observed C3 |
| --- | --- | --- | --- | --- | --- | --- |
| development_oof | 0.0-0.1 | 17609 | 17592 | 17 | 0.00588083 | 0.000965415 |
| development_oof | 0.1-0.2 | 158 | 156 | 2 | 0.14215 | 0.0126582 |
| development_oof | 0.2-0.3 | 77 | 70 | 7 | 0.248349 | 0.0909091 |
| development_oof | 0.3-0.4 | 61 | 51 | 10 | 0.352714 | 0.163934 |
| development_oof | 0.4-0.5 | 61 | 35 | 26 | 0.447167 | 0.42623 |
| development_oof | 0.5-0.6 | 42 | 23 | 19 | 0.546277 | 0.452381 |
| development_oof | 0.6-0.7 | 81 | 23 | 58 | 0.651963 | 0.716049 |
| development_oof | 0.7-0.8 | 127 | 32 | 95 | 0.756481 | 0.748031 |
| development_oof | 0.8-0.9 | 304 | 41 | 263 | 0.860313 | 0.865132 |
| development_oof | 0.9-1.0 | 4541 | 178 | 4363 | 0.983346 | 0.960802 |
| validation | 0.0-0.1 | 462 | 462 | 0 | 0.00657768 | 0 |
| validation | 0.1-0.2 | 7 | 7 | 0 | 0.139648 | 0 |
| validation | 0.2-0.3 | 1 | 1 | 0 | 0.214279 | 0 |
| validation | 0.3-0.4 | 1 | 1 | 0 | 0.301869 | 0 |
| validation | 0.4-0.5 | 2 | 2 | 0 | 0.469776 | 0 |
| validation | 0.5-0.6 | 3 | 3 | 0 | 0.565754 | 0 |
| validation | 0.6-0.7 | 0 | 0 | 0 | NA | NA |
| validation | 0.7-0.8 | 0 | 0 | 0 | NA | NA |
| validation | 0.8-0.9 | 2 | 2 | 0 | 0.83171 | 0 |
| validation | 0.9-1.0 | 120 | 0 | 120 | 0.99972 | 1 |
| test | 0.0-0.1 | 6589 | 6586 | 3 | 0.0122013 | 0.000455304 |
| test | 0.1-0.2 | 199 | 194 | 5 | 0.141853 | 0.0251256 |
| test | 0.2-0.3 | 99 | 96 | 3 | 0.239917 | 0.030303 |
| test | 0.3-0.4 | 80 | 74 | 6 | 0.344997 | 0.075 |
| test | 0.4-0.5 | 57 | 51 | 6 | 0.452277 | 0.105263 |
| test | 0.5-0.6 | 52 | 47 | 5 | 0.557044 | 0.0961538 |
| test | 0.6-0.7 | 58 | 50 | 8 | 0.657402 | 0.137931 |
| test | 0.7-0.8 | 71 | 52 | 19 | 0.746374 | 0.267606 |
| test | 0.8-0.9 | 105 | 84 | 21 | 0.859905 | 0.2 |
| test | 0.9-1.0 | 586 | 419 | 167 | 0.947411 | 0.284983 |

Test usable probabilities extend to 0.999743 despite a median of 0.00943; C3 probabilities extend down to 0.01399 despite a median of 0.97367. Usable p95 is 0.92019 and C3 p10 is 0.54806, showing substantial tail overlap despite good ranking. In the test 0.9–1.0 bin, **419 usable and 167 C3 windows** produce mean prediction 0.94741 but observed C3 fraction 0.28498. Of those 419 usable windows, **305 have template missing**, directly linking much of this bin's excess to the frozen missingness mapping. The remaining 114 are complete, so missingness is not the entire explanation.

Native C3 prevalence changes from 21.07% development / 20.07% validation to 3.09% test. The training objective gives each target class 50% weight and also reweights subjects within class, so its scores are not fitted to native test prevalence. Additionally, test usable feature distributions and missingness composition differ, and usable p95 rises from 0.0400 development to 0.9202 test. These observations are consistent with a combination of weighted-prior mismatch and subject/conditional feature shift; **prevalence alone is insufficient as an established explanation**, and their separate causal contributions cannot be identified here. AUROC 0.9686 measures ordering rather than probability accuracy; test AUPRC 0.5761 and PPV 25.23% coexist with this high-probability false-positive tail. Validation C3 all come from one different subject (122), limiting its reassurance about test transportability.

## 9. Ranked mechanisms and unresolved explanations

Categories are nonexclusive and their counts must not be summed. Ranking reflects strength of direct evidence for these cohorts, not a fitted causal allocation.

| Rank / category | Affected subjects / error counts | Evidence supporting | Evidence against / limits |
| --- | --- | --- | --- |
| 1 — D. Missing / unsupported evidence | 114: 11 FN; test: 347 FP (111:343, 104:4); plus 2 separate 111 abstentions | All 11 development template-missing C3 belong to 114; held-114 training has zero such positives. Final weighted missing-template mass is 93.96% C3. Missing-indicator contributions and opposite error directions are directly reconstructable. | 74/85 C3 misses and 378/725 requested usable FPs are complete. Pattern 001 is globally seen; only 011 is formally unsupported. Missing is not a target label. |
| 2 — C. Subject / domain shift | 100:6 FN; 114:20 FN; 124:73 FP; 111:23 FN and 629 FP; mechanisms overlap | Class-specific spectral/agreement/template distributions shift; low usable templates in 124; low spectral/agreement and increased missingness in 111. Held-out coefficients change materially. | Min/max generally cover the errors; central template distributions often remain separated. Headers alone do not identify a causal acquisition factor. Effects are not independently replicated. |
| 3 — F. Insufficient independent subject diversity | Structural limitation underlying development/test inference; no unique row allocation | Only five development C3 subjects, one missing-template C3 subject, one validation C3 subject and one test C3 subject; 113 has only two C3 windows. Serial clustering limits independent information. | Existing weights reduce 105 to 20% of positive mass; held-105 sensitivity remains 99.24%. This establishes fragility, not a numerical attribution of errors to sample size. |
| 4 — B. Current-feature overlap / proxy limitation | Candidate contribution to 74 complete C3 FN (100:6,105:36,114:9,111:23) and 378 complete requested FP (124:73,test:305) | Higher observed template values drive C3 misses; low usable template values drive complete FPs. Agreement overlap in 100 and spectral/agreement overlap in 111. Step-6 documents shared detector and selected-template limitations. | No proof of joint inseparability: 114 FN finite IQRs and the template FN IQRs in 100/111 remain distinct from same-subject usable central IQRs. No raw review identifies a specific shared artifact. |
| 5 — A. Likely decision-boundary issue | Most evident in 105:36 FN; a near-boundary part of 111:23 FN and 114:9 complete FN; not an exclusive count | 105 FN median absolute logit 0.305, IQR 0.177-0.495. Some 111/114 misses approach logit zero. | 114 missing FN median margin 8.229; 124 and test FP medians 3.563/2.541. Opposite error directions and strongly wrong cases make a global threshold explanation inadequate. |
| 6 — E. Annotation / transition ambiguity | 6 adjacent C3 FN: 100:1,111:5; zero in 105/114; these are candidates, not confirmed label errors | Some homogeneous C3 FN are the first/last eligible window next to a C1/C2 transition. | Matched FN adjacency is no higher than TP for 100/114/111; 79/85 misses are not grid-adjacent. No FN literally touches a boundary. Existing labels were not independently reassessed. |
| 7 — G. Unclear | Residual physical artifact, physiology and non-transition target/label mechanisms; unquantified | Caches explain scores but do not identify every physical failure or whether consensus labels match a stricter window-wide QRS-identifiability target. | Algebraic, support and missingness mechanisms are already clear for major cohorts; unclear physical causation is not evidence that all failures are unexplained. |

Coefficient instability is part of the subject/support mechanisms: the direction of agreement/template remains stable, but their balance, the intercept, spectral sign and missingness effect change. Current features are proxies for QRS usability: existing Step-6 evidence notes that two detectors can agree on the same artifact, and a high template mean can describe selected retained beats without establishing that every QRS in a window is identifiable. That offers a plausible representation limitation, but no new waveform evidence or new feature test establishes that it caused a particular error here. No omitted SQI, feature combination, nonlinear model or ablation was evaluated.

**Optional raw review skipped.** Cached feature, contribution, support and temporal evidence explains the model-side decision mechanisms sufficiently to choose a next experiment. A small trace sample could illustrate appearances but would not establish independent subject generalization or causally distinguish acquisition effects from annotation/target ambiguity. Physical artifact identity and residual label ambiguity remain explicitly unresolved. Raw windows inspected: zero.

## 10. Exactly one proposed next experiment — independent-subject replication

**Obtain a small, independently labeled C3-subject replication cohort and evaluate the unchanged frozen Stage-A model once. Do not change the model first.** This is a proposal only; no acquisition, labeling, scoring or fitting for that experiment has begun.

Prespecify a pilot of six additional C3-contributing subjects, with C1/C2 comparison windows from each and at least two documented acquisition settings. Select subjects/episodes using acquisition and blinded annotation criteria, never Stage-A predictions. Use the same fixed native 10-second eligibility and explicit QRS-identifiability target; two independent reviewers record usable/unreliable/indeterminate judgments before adjudication, retaining unresolved cases. The sample should include naturally occurring complete and template-missing evidence in both targets across more than one subject; if that support is absent, report the pilot as insufficient for that stratum instead of treating windows from one subject as replication. This is a targeted support pilot, not a prevalence estimate or clinical validation.

Freeze the current model, features, imputation, Stage 0, missingness policy and 0.5 threshold throughout. Report per-subject C3 misses, usable FPs, abstention coverage, and the same `000`/`001`/unsupported strata and fixed probability bins; aggregate subjects with equal importance and retain episode clustering. Primary question: do the opposite template-missing error directions and complete-feature failures recur across independent subjects under an independently assessed target? Do not optimize against the original test or this pilot, or fit a competing model within this experiment.

This single experiment addresses the strongest unresolved constraint: five C3 subjects, only one missing-template C3 subject, and errors tied to changing subject/target distributions. The observed failures do not identify one additional feature as the remedy, range exceedances cover almost none of the misses, and a nonlinear challenger would still depend on the same limited support. It is preferable to Stage B because detailed morphology assessment depends on a usable-QRS decision whose generalization is currently unstable; adding the downstream stage would not resolve the 85 observed C3 misses or the opposing false-unreliable problem.

## 11. Integrity and reproducibility

Numeric analysis code: [stage7a1_failure_analysis.py](../backend/research/stage7a1_failure_analysis.py). Results: [step7a1-stage-a-failure-analysis.json](../backend/research/results/step7a1-stage-a-failure-analysis.json). Run from backend with `python -m research.stage7a1_failure_analysis`; it refuses to overwrite existing analysis artifacts. It reconstructs only frozen logits and descriptive statistics, and guards logistic fitting and SQI extraction against invocation. The companion report adds interpretation; no application code calls this research analysis.

Checks matched all cohort counts, original row identity, frozen probability parity, annotation checksums, support membership, and the recorded protected-file hashes. The 326 protected paths include the original 322-file baseline plus Step-7A report/results/model and this analysis source. The machine-readable verification retains their hashes. No historical tests that fit models were rerun; the new analysis passed Ruff and direct analysis invariants.

| Frozen model | Unchanged SHA-256 |
| --- | --- |
| butqdb-sqi-v2-research.json | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| challenge2017-noise-sqi-v1.json | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| challenge2011-sqi-v2-research.json | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |
| stage7a-qrs-usability-logistic-research.json | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |

All four frozen model hashes, Step-1 staged runtime, Step-2 label-blind validation, Step-6 artifacts, importer, filtering, R-peak code and frontend remain unchanged. Models fitted: **0**. SQIs recomputed: **0**. Waveforms decoded: **0**. Threshold/calibration/feature/runtime/UI changes: **0**. No Stage B or deployment. **Stop at Step 7A.1.**
