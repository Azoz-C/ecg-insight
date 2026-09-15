"""Render Step-3 findings from its derived tables; never execute signal/model inference."""

import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

from research.step3_qdb_failure_analysis import ARTIFACTS, CONDITIONS, SNRS, output, read, save_json


def csv(name):
    return pd.read_csv(
        output(f"step3-qdb-{name}.csv"),
        dtype={"subject_id": str, "record_id": str},
        float_precision="round_trip",
    )


def number(value):
    if value is None or pd.isna(value):
        return "—"
    if isinstance(value, str):
        return value
    if abs(value) > 0 and abs(value) < 0.001:
        return f"{value:.3g}"
    return f"{value:.4f}".rstrip("0").rstrip(".")


def table(headers, rows):
    return "\n".join(
        ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
        + ["| " + " | ".join(number(v) for v in row) + " |" for row in rows]
    )


def iqr(median, q25, q75):
    return f"{number(median)} [{number(q25)}, {number(q75)}]"


def diagnosis():
    return [
        {
            "category": "INFERENCE BUG",
            "evidence": "not supported",
            "description": "Independent scalar JSON inference agrees with runtime within 7.11e-15; all cached native probabilities and classes reproduce. This verifies inference on cached features, not a new waveform-extraction audit.",
        },
        {
            "category": "LABEL/TARGET SEMANTIC MISMATCH",
            "evidence": "moderate evidence",
            "description": "Expert QRS visibility and one experimental detector's 30-second F1 are different targets. Baseline-wander behavior is consistent with preserved QRS detectability. Low-F1 ma/em cases expose practical disagreement but do not establish expert Class-3 ground truth.",
        },
        {
            "category": "DOMAIN SHIFT",
            "evidence": "strong evidence",
            "description": "Severe mixtures have very different class-conditional spectral/moment profiles from concentrated native Class 3. Marginal OOD is present even at baseline, does not rise monotonically with noise, and severe ma/em do not exceed the full training min/max range in any feature.",
        },
        {
            "category": "FEATURE LIMITATION",
            "evidence": "moderate evidence",
            "description": "Available SQIs detect substantial degradation, but detector agreement and self-template consistency are indirect proxies. The low-frequency ratio rises in every artifact family; clipping/flat fractions remain zero. Mathematical insensitivity of all features is not supported; insufficiency for reliable cross-domain QRS usability remains plausible.",
        },
        {
            "category": "MODEL DECISION-BOUNDARY LIMITATION",
            "evidence": "strong evidence",
            "description": "The +10.00093 baseline-ratio coefficient difference and +8.30005 intercept margin overwhelm opposing degradation terms. Lower median template correlation and kurtosis additionally favor Class 2. The effect precedes temperature calibration.",
        },
        {
            "category": "SOURCE-DATA / SUBJECT-DIVERSITY LIMITATION",
            "evidence": "strong evidence",
            "description": "Subject 105 supplies 97.39% of training and 90.60% of all retained Class-3 windows. Validation and test Class 3 each come from one other subject. Concentration is established; its causal share of the boundary problem is not identified without a future study.",
        },
    ]


def plot(probability, subjects):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(3, 3, figsize=(13, 9), sharex=True, constrained_layout=True)
    colors = ["#277da8", "#d87521", "#b63f5a"]
    x = np.arange(7)
    for col, noise in enumerate(ARTIFACTS):
        conditions = ["original"] + [f"{noise}_{snr}" for snr in SNRS]
        p = probability.set_index("condition").loc[conditions]
        for c, color in zip((1, 2, 3), colors, strict=True):
            axes[0, col].plot(x, p[f"p{c}_subject_mean_median"], color=color, marker="o", ms=3, label=f"P{c}")
        axes[0, col].set(
            title={"bw": "Baseline wander", "ma": "Muscle artifact", "em": "Electrode motion"}[noise],
            ylim=(-0.03, 1.03),
        )
        axes[1, col].plot(x, p.margin23_subject_mean_median, color="#634394", marker="o", ms=3)
        axes[1, col].fill_between(
            x, p.margin23_subject_mean_q25, p.margin23_subject_mean_q75, color="#634394", alpha=0.15
        )
        axes[1, col].axhline(0, color="#888888", linewidth=0.7)
        groups = subjects.groupby("condition").f1
        med = groups.median().loc[conditions]
        low, high = groups.quantile(0.25).loc[conditions], groups.quantile(0.75).loc[conditions]
        axes[2, col].plot(x, med, color="#31845b", marker="o", ms=3)
        axes[2, col].fill_between(x, low, high, color="#31845b", alpha=0.15)
        axes[2, col].set(
            ylim=(0.65, 1.02),
            xticks=x,
            xticklabels=["Orig", "+24", "+18", "+12", "+6", "0", "−6"],
            xlabel="SNR (dB)",
        )
        for row in range(3):
            axes[row, col].grid(alpha=0.15)
    axes[0, 0].set_ylabel("Calibrated probability")
    axes[1, 0].set_ylabel("Raw logit 2 − logit 3")
    axes[2, 0].set_ylabel("Cached R-peak F1")
    axes[0, 0].legend(loc="center left", fontsize=9)
    fig.suptitle(
        "Frozen QDB: probability, boundary margin, and detector performance\nMedians across 47 subject means; shaded bands show subject IQR",
        fontsize=14,
    )
    fig.savefig(output("step3-qdb-diagnostic-curves.png"), dpi=160)
    plt.close(fig)


def render():
    result = read(output("step3-qdb-failure-analysis.json"))
    coefficients = csv("coefficients")
    probability = csv("probability-trajectories")
    ranks = csv("contribution-ranking")
    source = csv("source-vs-stress")
    subjects = csv("subject-summary")
    segments = csv("segment-detector-relationships")
    cases = csv("case-review")
    case_segments = csv("case-segments")
    transitions = csv("class-transitions")
    ood = csv("ood-summary")
    distance = csv("centroid-distances")
    concentration = csv("source-class3-concentration")
    baseline = segments[segments.condition == "original"].set_index("segment_id")
    case_segments["original_f1"] = case_segments.segment_id.map(baseline.f1)
    case_segments["delta_f1"] = case_segments.f1 - case_segments.original_f1
    native = csv("window-diagnostics")
    original_classes = native[native.condition == "original"].set_index("window_id").qdb_class
    persistence = []
    for noise in ("ma", "em"):
        chosen_segments = set(case_segments[case_segments.noise_type == noise].segment_id)
        chosen = native[(native.condition == f"{noise}_-6") & native.segment_id.isin(chosen_segments)].copy()
        chosen["original_class"] = chosen.window_id.map(original_classes)
        persistence.append(
            {
                "artifact": noise,
                "original_class2_windows_in_lowest10_segments": int((chosen.original_class == 2).sum()),
                "class2_to_class2_windows_in_lowest10_segments": int(
                    ((chosen.original_class == 2) & (chosen.qdb_class == 2)).sum()
                ),
                "selected_segments": 10,
            }
        )
    diagnoses = diagnosis()
    endpoints = ["original", "bw_-6", "ma_-6", "em_-6"]
    result["diagnosis"] = diagnoses
    result["recommended_step4"] = (
        "First audit expert QRS detectability in a small subject-diverse set of severe ma/em and native Class-3 phenotypes, "
        "using matched 10-second reference-based detector outcomes. Examine subject-105 spectral specificity, "
        "baseline-ratio dependence and opposing template terms, and acquisition/quantization sensitivity. "
        "Pre-specify a subject-diverse external evaluation and separate morphology from QRS usability. "
        "Only after target/coverage checks should a separately authorized step consider feature or model changes. "
        "No Step-4 work is implemented here."
    )
    result["answers_to_final_questions"] = [
        "1. Runtime mathematics is correct on the tested cached features; maximum scalar-vs-runtime discrepancy 7.11e-15, all 8,208 cached native outputs also match.",
        "2. Rising baseline-wander ratio is multiplied by a strongly positive Class2-minus-Class3 coefficient; an already positive intercept and other boundary terms leave a large positive margin.",
        "3. Dominant feature: baseline_wander_ratio. Lower template_correlation_median and kurtosis_sqi also favor Class 2; shortened longest_flat_duration_seconds reduces its opposition to Class 2.",
        "4. Baseline_wander_ratio suppresses Class 3 most. Its -6 dB subject-mean median margin contributions are +26.22 ma, +15.92 em, +40.80 bw; the separate intercept contributes +8.30.",
        "5. Not generally: only 25.0% of ma and 2.31% of em windows are closer to the window-weighted training Class-2 centroid than Class 3. Equal-subject centroids change this to 60.88% and 45.37%. Individual class-conditional features differ sharply, so neither centroid proves semantic equivalence.",
        "6. Yes under the marginal central-range rule, but OOD already exists in every original window. Severe ma/em average 1.37/1.40 of 24 dimensions outside training 1st–99th percentiles; neither exceeds any training feature's full min/max range. This is distributional/conditional mismatch, not universal extreme extrapolation.",
        "7. No model-input feature is missing in Step 2. The unavailable low-template-correlation fraction is excluded from this artifact; its absence cannot activate an input indicator. Two centered template-missing indicators contribute a small constant, not a noise-dependent change.",
        "8. No: positive scalar temperature 1.3908075 preserves all argmaxes. Raw Class-2 attraction exists before calibration; calibration only changes probability sharpness.",
        "9. Broadly reasonable for bw: detector F1 barely changes and QRS-agreement/template features remain relatively high, consistent with preserved QRS usability. The study does not independently establish morphology degradation or expert labels for each window.",
        "10. Detector agreement and self-template features do deteriorate in ma/em, and several terms favor Class 3, but the learned margin weights overwhelm them. The worst cached ma F1 is 0.419 with all three windows Class 2; worst em F1 is 0.274 with all three Class 2. This is a practical target disagreement, not proof of expert unobservability.",
        "11. Seven subjects supply eligible Class-3 windows; subject 105 supplies 90.60% overall and 97.39% in training. Ten subjects have any annotated Class-3 seconds, including short intervals discarded by the fixed window rule. All validation Class 3 is subject 122 and all test Class 3 subject 111.",
        "12. A combination: strongest evidence concerns the learned boundary, class-conditional domain shift, and source subject concentration; moderate evidence concerns proxy-feature and label/detector target mismatch. Inference and calibration explanations are not supported.",
        "13. " + result["recommended_step4"],
    ]
    result["case_review"] = {
        "selected_segments": len(case_segments),
        "native_windows": len(cases),
        "ma_lowest_f1": float(case_segments[case_segments.noise_type == "ma"].f1.min()),
        "em_lowest_f1": float(case_segments[case_segments.noise_type == "em"].f1.min()),
        "unit_caution": "Parent 30-second F1 is not a 10-second window label.",
        "class2_persistence_in_lowest_f1_cases": persistence,
    }
    plot(probability, subjects)
    lines = [
        "# Step 3: BUT-QDB primary model failure analysis",
        "Diagnostic analysis of frozen artifacts. No training, recalibration, threshold experiments, model replacement, runtime change, or Step-4 implementation.",
        "## Main finding",
        "The runtime is mathematically correct. The principal measured mechanism is a learned Class-2-versus-Class-3 boundary that strongly rewards increasing baseline-wander ratio. That ratio rises in the cached muscle and electrode-motion mixtures as well as in baseline wander. Its contribution outweighs several features that correctly signal degradation. A highly concentrated source Class-3 phenotype makes the boundary poorly representative of these stress conditions.",
        "This is not explained by temperature calibration or new missing values. Nor is it generally explained by severe mixtures being closer to Class 2: the window-weighted training centroid comparison usually places severe ma/em closer to Class 3. The coefficient-weighted decision boundary and centroid distance answer different questions.",
        "## Inputs, units, and limits",
        "Reused 144 original and 2,592 noisy 30-second cached segments from 48 recordings / 47 documented subjects: 432 original and 7,776 stressed native 10-second QDB windows. Reused all 31,557 eligible QDB source windows and original split/annotation metadata. No ECG archives were re-extracted, no SQIs or detector outputs recomputed, and no full MIT-BIH inference rerun.",
        "Population summaries give each subject equal weight. Unless specified otherwise, probability/logit summaries are medians [IQR] across subject means; feature trajectories use medians across within-subject medians; contribution rankings use medians across within-subject mean contributions. Pooled source distributions describe what the frozen model saw; they are not held-out performance evidence. Medians of contributions do not generally sum to the median margin.",
        "R-peak F1, sensitivity, PPV, and Challenge probabilities apply to cached 30-second segments. QDB probabilities/logits are averaged for their descriptive relationship to those outcomes; QDB class remains a 10-second output. Adjacent windows, synthetic copies, and repeated recordings are not independent patients. No inferential p-values or invented confidence percentages are used.",
        "Native QDB distinguishes visible morphology (Class 1), impaired morphology with detectable QRS (Class 2), and unreliable QRS detectability (Class 3). These expert targets are not identical to one algorithm's F1. See the [official BUT-QDB documentation](https://physionet.org/content/butqdb/1.0.0/). The artifact names identify NSTDB noise recordings, not pure frequency bands; see [NSTDB documentation](https://physionet.org/content/nstdb/1.0.0/).",
        "## 1. Inference gate and exact mathematics",
        f"The independent scalar implementation uses ordered JSON values, explicit finite-value checks, training-median imputation, then all 12 indicator values; it standardizes using the frozen means/scales, uses scalar sums for all three logits, and implements stable softmax directly. The actual application inference was called for 21 representative real samples and 12 missingness probes, covering every indicator, absent keys, None, NaN, and infinity. Maximum discrepancy: **{result['runtime_parity']['max_error']:.3g}**, with absolute tolerance **1e-12** and relative tolerance zero. Exact loaded JSON state equality checks feature order, preprocessing parameters, coefficients, intercepts, and calibration.",
        f"All 8,208 cached probabilities also agree with the directly reconstructed feature contributions (maximum error {result['full_cache_checks']['all_8208_cached_probabilities_max_error']:.3g}); all cached classes agree. Contributions reconstruct all logits and the Class2–Class3 margin within 1e-12. The analysis gate raises an error before scientific interpretation if parity fails. Verification deliberately reuses features; it does not claim a new audit of signal extraction.",
        "```text\nx = [imputed SQIs in artifact order, corresponding 0/1 missing indicators]\nz[j] = (x[j] - mean[j]) / scale[j]\nL[c] = intercept[c] + sum_j z[j] * coefficient[c,j]\nmargin23 = 8.3000468275 + sum_j z[j] * (coefficient[2,j] - coefficient[3,j])\nP[c] = exp(L[c]/T) / sum_k exp(L[k]/T), using stable max subtraction\n```",
        "## 2. Frozen model audit",
        f"12 base SQIs + 12 missing indicators = 24 inputs. Multinomial logistic regression, L2, lbfgs, selected C=10, balanced training class weights; no oversampling. Temperature = {result['model_audit']['temperature']:.10f}. Intercepts (C1, C2, C3): "
        + ", ".join(number(v) for v in result["model_audit"]["intercepts"])
        + ". The Class2–Class3 intercept contribution is **+8.30005**, separate from every feature term.",
        table(
            ["Partition", "Subjects", "Class 1", "Class 2", "Class 3"],
            [
                [k, v["subject_count"], *[v["class_distribution"][str(c)] for c in (1, 2, 3)]]
                for k, v in result["model_audit"]["split_class_counts"].items()
            ],
        ),
        "All coefficients below multiply standardized inputs. Complete imputation/scaler values at full stored precision are in [the coefficient CSV](step3-qdb-coefficients.csv) and the JSON report; the frozen artifact is unchanged.",
        table(
            ["Index", "Feature", "C1", "C2", "C3", "C2 − C3"],
            [
                [
                    r.feature_index,
                    r.feature,
                    r.class1_coefficient,
                    r.class2_coefficient,
                    r.class3_coefficient,
                    r.class2_minus_class3_coefficient,
                ]
                for r in coefficients.itertuples()
            ],
        ),
        "## 3. Probabilities, logits, and calibration",
        "Medians across subject means at every condition are shown below. CSV columns additionally provide pooled-window medians, subject IQRs, and equal-subject population means. Independently summarized probability medians need not sum to one, nor is softmax(mean logits) the mean probability.",
        table(
            ["Condition", "P1", "P2", "P3", "Raw L1", "Raw L2", "Raw L3", "L2 − L3"],
            [
                [
                    r.condition,
                    *[
                        getattr(r, f"{m}_subject_mean_median")
                        for m in ("p1", "p2", "p3", "logit1", "logit2", "logit3", "margin23")
                    ],
                ]
                for r in probability.itertuples()
            ],
        ),
        "For severe ma/em, **both Class-2 and Class-3 raw logits rise**, while Class 1 falls sharply. Class 2 wins their competition: Class 3 does not have to decrease in absolute logit value for P3 to remain small. In bw, L2 rises and L3 falls. For em, P3 initially rises as noise worsens and then declines at the last SNR; argmax conceals some subdominant movement. For ma, median P3 is lower at −6 dB than originally.",
        "Positive scalar temperature preserves every argmax; empirically **0/8,208** decisions change. Raw/calibrated P3 comparison follows; all three raw probabilities at every condition are retained in the trajectory CSV. Calibration changes sharpness, not the observed preference for Class 2.",
        table(
            ["Condition", "Raw P3 median of subject means", "Calibrated P3 median of subject means"],
            [
                [r.condition, r.raw_p3_subject_mean_median, r.p3_subject_mean_median]
                for r in probability.itertuples()
                if r.condition in endpoints
            ],
        ),
        "![Subject probability, margin, and detector trajectories](step3-qdb-diagnostic-curves.png)",
        "## 4. Exact terms driving Class 2 over Class 3",
        "The coefficient difference for baseline_wander_ratio is **+10.00093 per training SD**. Its Class-2 coefficient is +3.58554 and its Class-3 coefficient −6.41539. A ratio increase therefore raises Class 2 and suppresses Class 3 relative to it. The observed ma/em record families contain low-frequency energy: their names do not imply that this spectral ratio should remain small.",
        "Median template correlation and mean template correlation have opposing Class2-versus-Class3 slopes. A decline in the median contributes toward Class 2 (coefficient difference −1.08818), while a decline in the mean contributes toward Class 3 (+4.76290). Falling kurtosis also favors Class 2 (−0.45947). Shorter exact flat runs reduce a negative contribution to the margin; this is a change toward Class 2, even when the endpoint contribution remains negative.",
    ]
    for noise in ARTIFACTS:
        group = ranks[ranks.noise_type == noise]
        top_positive = group[group.contribution_median > 0].nlargest(3, "contribution_median")
        top_negative = group[group.contribution_median < 0].nsmallest(4, "contribution_median")
        lines += [
            f"### {noise}, −6 dB",
            "Positive terms favor Class 2 against 3; negative terms favor Class 3. Units are raw logits. The intercept adds +8.30005 in every window.",
            table(
                [
                    "Direction",
                    "Feature",
                    "Contribution median [IQR]",
                    "Paired change from original median [IQR]",
                ],
                [
                    [
                        "Class 2" if r.contribution_median > 0 else "Class 3",
                        r.feature,
                        iqr(r.contribution_median, r.contribution_q25, r.contribution_q75),
                        iqr(r.paired_change_median, r.paired_change_q25, r.paired_change_q75),
                    ]
                    for r in pd.concat([top_positive, top_negative]).itertuples()
                ],
            ),
        ]
    lines += [
        "The strong positive baseline term exceeds the opposing mean-template, spectral, skewness, and detector-agreement terms. This is an exact explanation of the frozen outputs, not an intervention or proof that changing one feature would improve validation. All per-window, per-feature Class-1/2/3 and margin contributions, including intercepts, are in [the contribution CSV](step3-qdb-logit-contributions.csv).",
        "## 5. Native-window class transitions",
        "Counts are matched ORIGINAL → stressed native windows, each condition totaling 432. Columns cover all nine transitions; there is no 30-second QDB class. Conditional rates and subject-equal rates are also exported.",
        table(
            ["Condition"] + [f"{a}→{b}" for a in (1, 2, 3) for b in (1, 2, 3)],
            [
                [condition]
                + [
                    int(
                        transitions[
                            (transitions.condition == condition)
                            & (transitions.original_class == a)
                            & (transitions.stressed_class == b)
                        ]["count"].iloc[0]
                    )
                    for a in (1, 2, 3)
                    for b in (1, 2, 3)
                ]
                for condition in CONDITIONS[1:]
            ],
        ),
        "At −6 dB, ma moves 333/339 original Class-1 windows into Class 2 and retains 61/62 original Class-2 windows there; em moves 316/339 and retains 60/62. Original Class-3 windows also commonly move to Class 2: 30/31 ma and 29/31 em. These are predictions, not reference labels.",
        "## 6. Feature trajectories and source comparison",
        "Every one of the 24 model inputs has seven-condition raw and standardized subject summaries and within-subject worsening-SNR correlations in [feature trajectories](step3-qdb-feature-trajectories.csv). Undefined correlations denote constant trajectories. [Individual subject trends](step3-qdb-feature-subject-trends.csv) retain variability and paired standardized changes.",
        "Baseline ratio rises systematically (median within-subject rank correlation: bw +1, ma +1, em +0.964). Template mean/median and spectral SQI fall strongly in ma/em; detector agreement falls with median correlations about −0.87/−0.88. Thus the feature set is not blind to degradation. Flat fraction, clipping fraction, and longest clipped run remain zero, so they add no noise trajectory information. Their absence is expected for many additive mixtures, not evidence that the signal is usable.",
        "The table compares pooled training-class median [IQR] with pooled stress-window median [IQR], all in original feature units. Other partitions, all-source summaries, standardized medians, class percentiles, IQR overlap, and full-range checks are in [source versus stress](step3-qdb-source-vs-stress.csv). Training rows explain the frozen fit; they are never reported as independent validation.",
    ]
    source_rows = []
    for feature in result["model_audit"]["base_features"]:
        values = []
        for population in (
            "QDB Class 1",
            "QDB Class 2",
            "QDB Class 3",
            "original",
            "ma_-6",
            "em_-6",
            "bw_-6",
        ):
            group = source[
                (source.reference_partition == "train")
                & (source.feature == feature)
                & (source.population == population)
            ]
            row = group.iloc[0]
            values.append(iqr(row["median"], row.q25, row.q75))
        source_rows.append([feature] + values)
    lines += [
        table(["Feature", "QDB C1", "QDB C2", "QDB C3", "Original", "ma −6", "em −6", "bw −6"], source_rows),
        "Training Class 3 has median baseline ratio **0.000017**, compared with **0.3593 ma** and **0.2108 em** at −6 dB. Their stress medians sit above the **99.97th / 99.95th** percentile of that Class-3 distribution. Their spectral SQI and kurtosis lie near its lower 2nd percentile, while mean template correlation is around its 92nd percentile. This combination is poorly represented by the dominant source Class-3 phenotype. It also differs from Class 2 on multiple coordinates; no universal Class-2 resemblance is claimed.",
        "Class-2 overlap is coordinate-dependent: 98.6% ma / 97.5% em detector-agreement values and 99.1% ma / 100% em baseline ratios fall inside the broad training Class-2 1st–99th percentile range. Yet only 31.9% / 27.5% detector agreement and 0.9% / 16.4% baseline ratio fall inside its IQR. Flat/clipping features overlap Class 2 completely at zero, but also overlap Class 3 and are not distinguishing evidence. Strong central Class-2 resemblance across the full feature set is therefore not established.",
        "### Geometric comparison",
        "Euclidean distance uses the exact 24-dimensional frozen imputed/scaled feature space. Primary reference: training only. All-source and equal-subject centroid summaries are sensitivity descriptions, not models or new splits.",
        table(
            [
                "Reference",
                "Centroid weighting",
                "Condition",
                "% windows closer C2 than C3",
                "Median subject-mean distance C2",
                "Distance C3",
            ],
            [
                [
                    r.reference_partition,
                    r.centroid_weighting,
                    r.condition,
                    100 * r.fraction_windows_closer2than3,
                    r.d2_subject_median,
                    r.d3_subject_median,
                ]
                for r in distance.itertuples()
                if r.condition in ("ma_-6", "em_-6")
            ],
        ),
        "With training window-weighted centroids, **75.0% of ma and 97.7% of em windows are closer to Class 3 than Class 2**, despite predominantly Class-2 model outputs. Equal-subject centroids materially change the result. This instability is informative about subject concentration. Correlated features and missingness indicators can distort Euclidean geometry, although all stress inputs are available here. Distance is not evidence that expert QRS visibility matches a native label.",
        "## 7. Cheap OOD and missingness checks",
        "A window's OOD count is the number of standardized coordinates strictly outside the source training 1st–99th percentile range. All 24 coordinates, including 12 indicators, remain in the denominator; base-only counts are available. The all-source reference is a separately labeled descriptive sensitivity check. This marginal rule is not a new classifier and does not test joint or class-conditional novelty.",
        table(
            [
                "Condition",
                "Mean OOD count / 24",
                "% windows with any OOD",
                "% beyond any full training min/max",
            ],
            [
                [
                    r.condition,
                    r.window_mean_count,
                    100 * r.fraction_windows_any_ood,
                    100 * r.fraction_windows_beyond_observed_range,
                ]
                for r in ood.itertuples()
                if r.reference_partition == "train"
            ],
        ),
        "Severe ma/em average **1.37 / 1.40 OOD features**, and **93.75% / 84.72%** of their windows have at least one. However, **100% of originals already have an OOD feature**, chiefly longest flat-run duration. These counts do not rise monotonically with added noise. No −6 dB ma/em window exceeds any feature's full observed training range. Strong class-conditional mismatch and modest marginal OOD can coexist.",
        "At −6 dB, longest-flat duration is outside the central range in 83.1% ma / 59.3% em; template-correlation median in 32.6% / 28.2%; powerline ratio in 41.9% em. Original longest-flat duration exceeds the source central range in every window. That feature uses numerical equality and duration in seconds; the 360-Hz MIT-BIH versus 1,000-Hz QDB sampling/quantization difference is a plausible contributor, not an isolated causal finding.",
        "**Zero missing values among the 12 model-input SQIs in all 8,208 Step-2 native windows.** No indicator activates under noise. The two template-missing indicators each contribute a small constant +0.02610 to the margin when absent flags are zero after centering; their noise-dependent change is zero. If activated, each would shift the margin about −8.13 toward Class 3. The unavailable low_template_correlation_fraction is excluded from the model entirely. The 30-second display summary's unavailable powerline SQI is also not the native input: native QDB powerline features are present. See [missingness by condition and feature](step3-qdb-missingness.csv).",
        "## 8. Subject-level behavior and objective R-peak performance",
        table(
            [
                "Artifact",
                "% subjects P2 increases",
                "% P3 increases",
                "% P3 decreases",
                "% predominantly C2 at −6",
            ],
            [
                [
                    noise,
                    *[
                        result["subject_summary"][noise][key]
                        for key in (
                            "percent_mean_p2_increases",
                            "percent_mean_p3_increases",
                            "percent_mean_p3_decreases",
                            "percent_predominantly_class2",
                        )
                    ],
                ]
                for noise in ARTIFACTS
            ],
        ),
        "Predominantly Class 2 means more than half the subject's native windows, not a newly assigned subject/segment label. **All 47 subjects** show P2 increases and predominantly Class-2 endpoints for ma/em. The effect is broad, despite source Class-3 concentration. P3 decreases in 38/47 ma subjects and increases in 31/47 em subjects, so the two artifact families should not be collapsed.",
        table(
            ["Condition", "Equal-subject mean F1", "Sensitivity", "PPV", "Challenge warning fraction"],
            [
                [condition]
                + subjects[subjects.condition == condition][["f1", "sensitivity", "ppv", "challenge_warning"]]
                .mean()
                .tolist()
                for condition in endpoints
            ],
        ),
        "F1 drops from **0.9869 to 0.9158 ma / 0.8676 em** by equal-subject mean, with larger declines in PPV than sensitivity and severe tails concealed by the population median. Subject-level within-condition distributions and paired changes are retained, not replaced by a pooled patient count. The cached detector is Pan–Tompkins-inspired; detector-agreement SQI uses XQRS/GQRS and is not reference-based F1. These measures can disagree.",
        table(
            ["Artifact", "QDB quantity", "F1 correlation median [IQR]", "Subjects with defined correlation"],
            [
                [r.noise_type, r.qdb_metric, iqr(r.median, r.q25, r.q75), r.n]
                for r in csv("detector-relationship-summary").itertuples()
                if r.detector_metric == "f1"
            ],
        ),
        "Correlations are within-subject, across seven condition means; repeated noisy copies are never independent patients. P2 and the Class2–Class3 margin generally rise as F1 falls. ma P3 often falls with F1, whereas em P3 more often rises as F1 falls. Sensitivity and PPV relationships are also exported. Constant trajectories are undefined rather than assigned zero correlation.",
        "## 9. Deterministic lowest-F1 case review",
        "Selected 10 lowest-F1 ma and 10 lowest-F1 em segments at −6 dB, using stable F1/subject/record/segment tie-breaking. Five bw segments span F1-order quantiles. The table uses mean native probabilities only as descriptions; the three native classes are explicitly listed. [Complete case review](step3-qdb-case-review.csv) contains all 75 native windows, each with P1/P2/P3, class, raw margin, positive/negative contribution rankings, all 12 SQIs, Challenge probability/flag, subject, record, and parent-segment detector metrics. F1 is never treated as a 10-second label.",
    ]
    case_rows = []
    for row in case_segments.itertuples():
        native = cases[
            (cases.noise_type == row.noise_type) & (cases.segment_id == row.segment_id)
        ].sort_values("window_index")
        case_rows.append(
            [
                row.noise_type,
                row.subject_id,
                row.segment_id,
                row.f1,
                row.delta_f1,
                "/".join(str(v) for v in native.qdb_class),
                row.p2,
                row.p3,
                f"{number(row.challenge_probability)} / {int(row.challenge_warning)}",
            ]
        )
    lines += [
        table(
            [
                "Artifact",
                "Subject",
                "Segment",
                "F1",
                "Δ F1",
                "Native classes",
                "Mean P2",
                "Mean P3",
                "Challenge P / flag",
            ],
            case_rows,
        ),
        "All three windows of ma segment 124_0 are Class 2 although F1 is 0.4194 and Challenge P is 0.9606. For em 228_0, F1 is 0.2740, all three windows remain Class 2, mean P2 is 0.8365, and Challenge P is 0.5347. These are informative functional disagreements. They do not demonstrate that all beats in all three windows are invisible to an expert. No hundreds-of-waveforms review or new inference was performed.",
        table(
            ["Lowest-10 cohort", "Originally Class-2 windows", "Still Class 2 at −6 dB"],
            [
                [
                    p["artifact"],
                    p["original_class2_windows_in_lowest10_segments"],
                    p["class2_to_class2_windows_in_lowest10_segments"],
                ]
                for p in persistence
            ],
        ),
        "## 10. Native Class-3 subject diversity",
        table(
            [
                "Subject",
                "Partition",
                "C1 windows",
                "C2 windows",
                "C3 windows",
                "% all C3 windows",
                "Annotated C3 seconds",
            ],
            [
                [
                    r.subject_id,
                    r.partition,
                    r.class1_windows,
                    r.class2_windows,
                    r.class3_windows,
                    100 * r.fraction_all_class3_windows,
                    r.class3_annotated_seconds,
                ]
                for r in concentration.itertuples()
            ],
        ),
        "**7/15 subjects have retained Class-3 windows**, while **10/15 have any Class-3 annotated seconds**; short/boundary-crossing intervals account for this difference. Subject 105 supplies 4,733/5,224 (90.60%) retained Class-3 windows and 4,733/4,860 (97.39%) training Class-3 windows. Top two/three subjects supply 95.27%/97.57% of all retained Class 3. Its concentration also persists before window selection: the largest subject supplies 86.98% of all annotated Class-3 seconds.",
        "All 120 validation Class-3 windows are subject 122; all 244 test Class-3 windows are subject 111. The frozen source test already correctly recognized only 13/244 Class-3 windows (5.33% recall), assigning 203 to Class 2 and 28 to Class 1. This is pre-existing held-out evidence, limited to one Class-3 test subject. Training/validation counts are descriptions, not independent corroborating accuracy. No split was changed or constructed.",
        "## 11. Baseline wander versus ma/em",
        "For bw, QRS detector performance changes little (mean F1 0.9869 → 0.9857); Challenge warning frequency is unchanged; detector agreement and template consistency remain relatively high. A shift from Class 1 toward Class 2 with almost no Class 3 is therefore scientifically reasonable for the QRS-usability target. This study does not measure expert morphology labels, so it does not establish that every morphology judgment is correct.",
        "For ma/em, several SQIs move strongly toward degraded morphology/detection, and reference-based detector performance declines. Class-3 rarity is primarily explained by the learned boundary's relative weighting in a shifted feature distribution; insufficiently diverse native Class-3 examples provide a plausible source of that geometry. Proxy features and expert-versus-algorithm target mismatch further limit interpretation. A single-factor or purely semantic explanation is not supported.",
        "## 12. Evidence classification",
        table(
            ["Category", "Evidence", "Interpretation"],
            [[d["category"], d["evidence"], d["description"]] for d in diagnoses],
        ),
        "## 13. Answers to the final questions",
        *result["answers_to_final_questions"],
        "## 14. Verification and reproducibility",
        "Run from backend with the existing environment: `python -m research.step3_qdb_failure_analysis`. It consumes frozen inputs read-only and writes only Step-3 outputs. It refuses to proceed if protected files differ from the initial manifest or inference parity fails. The report renderer can be rerun independently with `python -m research.step3_qdb_failure_report`; it reads only derived Step-3 tables.",
        "Targeted checks cover an independently hand-calculated imputation/scaling/coefficient/calibration example, real runtime parity and an injected discrepancy that must abort, exact deterministic cache loading, all nine transition counts, reconstruction from exported per-feature contributions, native source-label/split provenance, and protected model/runtime/Step-2 hashes. No browser or frontend tests run.",
        "All frozen model hashes, Step-1 runtime, Step-2 artifacts, earlier research outputs, and protected frontend files remain unchanged. Full before/after manifests are in [verification](step3-qdb-verification.json). The initial manifest also covers existing extracted research datasets; these were only hashed, never re-extracted or processed.",
        "**NO model retraining. NO threshold changes. NO runtime changes. NO frontend changes. NO Step-1 changes. NO Step-2 result changes. ALL frozen hashes unchanged. Stop after Step 3.**",
    ]
    tests_path = output("step3-qdb-tests.xml")
    if tests_path.exists():
        suite = ET.parse(tests_path).getroot().find("testsuite")
        tests = {k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")}
        result["targeted_tests"] = tests
        lines.insert(
            -1,
            f"Targeted test result: {tests['tests']} passed; {tests['failures']} failures, {tests['errors']} errors.",
        )
    save_json("step3-qdb-failure-analysis.json", result)
    output("step3-qdb-failure-analysis.md").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {"report": str(output("step3-qdb-failure-analysis.md")), "diagnosis_categories": len(diagnoses)}
        )
    )


if __name__ == "__main__":
    render()
