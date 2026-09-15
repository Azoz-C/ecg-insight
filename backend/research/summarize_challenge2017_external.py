"""Readable scientific report of the completed frozen cross-dataset proxy study."""

from research.evaluate_challenge2017_on_butqdb import (
    CHALLENGE,
    COMBINATION,
    EXTERNAL,
    PROTOCOL,
    QDB,
    REPORTS,
    RESCUE,
    RUN_AUDIT,
    SEGMENT_FEATURES,
    SEGMENT_PRED,
    WINDOW_PRED,
    read,
    require_new,
    unchanged,
)
from research.prepare_butqdb import sha256_file


def pct(value):
    return "Undefined" if value is None else f"{100 * value:.2f}%"


def dec(value):
    return "Undefined" if value is None else f"{value:.6f}"


def table(headers, rows):
    return "\n".join(
        [
            "| " + " | ".join(map(str, headers)) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
            *["| " + " | ".join(map(str, row)) + " |" for row in rows],
        ]
    )


def link(path, title=None):
    return f"[{title or path.name}](<{path.as_posix()}>)"


def metric_table(data):
    rows = []
    for name, m in data.items():
        rows.append(
            [
                name,
                str(m["confusion_matrix_rows_true_columns_flagged"]),
                pct(m["class_3_recall"]),
                pct(m["class_3_precision"]),
                pct(m["specificity"]),
                pct(m["F1"]),
                pct(m["balanced_accuracy"]),
                m["false_negatives"],
                m["false_positives"],
            ]
        )
    return table(
        [
            "Operating point / rule",
            "[[TN,FP],[FN,TP]]",
            "C3 recall",
            "C3 precision",
            "Specificity",
            "F1",
            "Balanced accuracy",
            "FN",
            "FP",
        ],
        rows,
    )


def distribution_table(distributions):
    return table(
        ["Native class", "Count", "Mean", "Median", "p10", "p25", "p75", "p90"],
        [
            [c, d["count"], *[dec(d[k]) for k in ("mean", "median", "p10", "p25", "p75", "p90")]]
            for c, d in distributions.items()
        ],
    )


def subject_table(analysis):
    rows = []
    for subject, d in analysis["per_subject"].items():
        for threshold, m in d["threshold_metrics"].items():
            rows.append(
                [
                    subject,
                    threshold,
                    d["unit_count"],
                    *d["native_class_counts"].values(),
                    m["flagged"],
                    m["positive_class_3"] - m["false_negatives"],
                    m["false_positives"],
                    m["false_negatives"],
                ]
            )
    return table(
        ["Subject", "Threshold", "Units", "C1", "C2", "C3", "Challenge flags", "True C3 flagged", "FP", "FN"],
        rows,
    )


def alarm_table(data):
    return table(
        [
            "True class",
            "Windows",
            "QDB FP count (rate)",
            "Challenge FP count (rate)",
            "Either FP count (rate)",
            "Both FP count (rate)",
        ],
        [
            [
                c,
                d["windows"],
                *[f"{d[k]['count']} ({pct(d[k]['rate'])})" for k in ("QDB", "Challenge", "either", "both")],
            ]
            for c, d in data.items()
        ],
    )


def summarize():
    output = REPORTS / "challenge2017-on-butqdb-report.md"
    require_new([output])
    result, protocol = read(EXTERNAL), read(PROTOCOL)
    rescue, combinations = read(RESCUE), read(COMBINATION)
    verification = read(REPORTS / "challenge2017-on-butqdb-verification.json")
    assert verification["status"] == "passed" and verification["external_report_sha256"] == sha256_file(
        EXTERNAL
    )
    primary = result["primary_30_second_segments"]
    secondary = result["secondary_out_of_domain_10_second_stress_test"]
    m = primary["threshold_metrics"]["frozen"]
    r = rescue["primary_30s_context"]["frozen"]
    cov = result["coverage"]
    frozen = result["thresholds"]["frozen"]
    full_key = "all_test_windows_uncovered_supplies_no_flag"
    parts = [
        "# Challenge 2017 on BUT QDB: strict external cross-dataset proxy evaluation",
        f"The independently trained Challenge 2017 detector provides complementary flags on this frozen QDB test population. At its unchanged operating threshold ({frozen:.10f}), it flags {m['positive_class_3'] - m['false_negatives']} of {m['positive_class_3']} eligible Class-3 30-second segments (recall {pct(m['class_3_recall'])}) and covers {r['challenge_rescue_count']} of the QDB model's 231 missed Class-3 windows (rescue {pct(r['challenge_rescue_rate_all_QDB_misses'])}). The cost is {m['false_positives']} false-positive segments, with precision {pct(m['class_3_precision'])}. These findings support further research on a separate review warning; they do not establish a deployable quality gate.",
        "Every reported detection metric is **cross-dataset proxy performance**. BUT QDB Class 3 means QRS complexes are not reliably detectable; Challenge 2017 ~ means a recording is too noisy to classify. These are related but non-equivalent targets. This is neither clinical validation nor direct target validation.",
        "Native QDB Class 1 means P/QRS/T morphology is usable; Class 2 means QRS detection remains reliable while morphology is degraded; Class 3 means QRS detection is unreliable. Only for this external proxy analysis, Class 3 is positive and Classes 1+2 are negative.",
        f"**Frozen model reproduction and integrity.** Both exported models reproduce their original saved probabilities: maximum absolute error {protocol['frozen_reproduction']['Challenge_max_absolute_probability_error']:.3e} for Challenge and {protocol['frozen_reproduction']['QDB_max_absolute_probability_error']:.3e} for QDB. QDB native class predictions reproduce exactly. The saved QDB prediction file confirms 244 true Class-3 windows, 13 predicted Class 3 and 231 missed. Model SHA-256 values are identical before and after:",
        table(
            ["Model", "SHA-256 before = after"],
            [[p.split("\\")[-1], f"`{h}`"] for p, h in result["model_hashes_before"].items()],
        ),
        f"The actual saved Challenge threshold `{frozen:.17g}` was used. The requested display value `0.0992734456` gives identical flags on every external segment and stress-test window. The reference threshold 0.5 is also reported. There was no threshold search, calibration fit, preprocessing fit, coefficient fit or change to SQI extraction. The evaluation protocol was saved before external inference at `{protocol['created_before_external_inference']}`. All pre-existing models, reports, feature tables and protected application sources remain unchanged.",
        "**Feature compatibility.** Every one of the 50 retained Challenge aggregate features can be constructed from existing QDB SQI-v2 rows. Incompatible retained features: **none**. The exact saved feature order, 50 appended missingness indicators, training medians, population means/scales, coefficients/intercept and Platt mapping are used unchanged. Missing aggregates retain missing status and invoke the saved imputation/indicator behavior; they are never replaced by an invented zero.",
        "Both sources use `ecg-sqi-v2.0`. QDB features were extracted at 1000 Hz and Challenge features at 300 Hz. The saved configurations match except QDB specifies 50 Hz mains and Challenge leaves mains unspecified. Inspection of the unchanged extractor shows that this setting affects only `powerline_ratio`; none of the 50 retained Challenge features use it. Sampling and acquisition differences remain a domain limitation. No ECGs were resampled or re-extracted. The complete ordered feature mapping and external unavailable-value counts are in the JSON report.",
        "The unchanged aggregation helper computes median, mean, min, max and linear p10/p90 over finite available values, plus fraction unavailable. A completely unavailable value summary remains missing. The primary inputs contain three existing windows each; the secondary inputs contain one. No new supervised window labels or new preprocessing parameters are created.",
        "**Population and primary segment construction.** The original QDB split audit and frozen model both identify test subjects **104, 111 and 115**. No new split was created. QDB training/validation subjects were excluded from every external performance comparison. No optional all-subject analysis was run.",
        protocol["primary"],
        "Thirty seconds matches the Challenge training dataset's median recording duration. Segment boundaries are chosen from true native QDB classes only, before examining Challenge scores. This is a label-informed diagnostic experiment: class-homogeneous boundaries would not be known when processing a new unlabeled recording.",
        table(
            [
                "Native class",
                "Original test windows",
                "Eligible 30-s segments",
                "Covered windows",
                "Uncovered windows",
            ],
            [
                [c, d["test_windows"], d["segments"], d["covered_windows"], d["uncovered_windows"]]
                for c, d in cov["by_native_class"].items()
            ],
        ),
        f"Total: **{primary['unit_count']:,} segments**, covering {cov['covered_windows']:,}/{cov['covered_windows'] + cov['uncovered_windows']:,} windows ({pct(cov['coverage_fraction'])}). Across {cov['homogeneous_runs']} homogeneous runs, {cov['uncovered_windows']} leftover windows could not form a complete triple. In particular, 61 of 244 Class-3 windows are outside the primary segment analysis; 56 of these were missed by QDB. They remain visible in the full-denominator rescue calculation and in the secondary stress test.",
        "**Primary 30-second cross-dataset proxy performance.** Positive = Class 3; negative = Classes 1+2. Confusion matrices use true rows and flagged columns, ordered `[negative, positive]`, hence `[[TN, FP], [FN, TP]]`. This table uses segments as the unit, not windows.",
        metric_table(primary["threshold_metrics"]),
        table(
            ["Threshold-independent proxy measure", "Primary result"],
            [
                ["AUROC", dec(primary["probability_metrics"]["AUROC"])],
                [
                    "Class-3 AUPRC (average precision)",
                    dec(primary["probability_metrics"]["class_3_AUPRC_average_precision"]),
                ],
                [
                    "Class-3 prevalence / AP reference",
                    dec(primary["probability_metrics"]["class_3_prevalence"]),
                ],
                [
                    "Descriptive proxy Brier score",
                    dec(primary["probability_metrics"]["descriptive_proxy_Brier"]),
                ],
            ],
        ),
        "At the frozen threshold, 74/999 Class-1 segments are false alarms (7.41%), as are 178/1,312 Class-2 segments (13.57%). At 0.5, these counts are 0/999 and 47/1,312 (3.58%). Class 2 is degraded but remains QRS-usable according to the native QDB target; its false alerts cannot be counted as successful Class-3 detections.",
        "**Class 1 versus Class 3, and Class 2 versus Class 3.** These are separate primary segment comparisons; each keeps all 61 positive segments and restricts negatives to the named class. Precision/AP change with the comparison population and prevalence.",
    ]
    for name, pair in primary["pairwise_classes"].items():
        parts += [
            f"**{name.replace('_', ' ')} — cross-dataset proxy performance.** AUROC {dec(pair['probability_metrics']['AUROC'])}; Class-3 average precision {dec(pair['probability_metrics']['class_3_AUPRC_average_precision'])}.",
            metric_table(pair["threshold_metrics"]),
        ]
    parts += [
        "**Rescuing the frozen QDB failures.** To compare models with different output units, a Challenge 30-second segment flag supplies a contextual warning to its three constituent QDB windows. It is not three independently trained Challenge predictions. The QDB detector is positive only when its original native argmax prediction is Class 3; no new QDB threshold or segment voting rule is introduced.",
        table(
            [
                "Threshold",
                "QDB misses",
                "Misses covered by segments",
                "Rescued windows",
                "Rescue / all 231 misses",
                "Rescue / covered 175 misses",
            ],
            [
                [
                    name,
                    d["QDB_missed"],
                    d["covered_QDB_misses"],
                    d["challenge_rescue_count"],
                    pct(d["challenge_rescue_rate_all_QDB_misses"]),
                    pct(d["challenge_rescue_rate_covered_QDB_misses"]),
                ]
                for name, d in rescue["primary_30s_context"].items()
            ],
        ),
        "The 183 Class-3 windows covered by primary segments include 8 QDB detections and 175 QDB misses. Their paired detection contingency is:",
        table(
            ["Threshold", "Both detect", "QDB only", "Challenge only", "Neither detects on covered data"],
            [
                [name, *d["covered_class_3_contingency"].values()]
                for name, d in rescue["primary_30s_context"].items()
            ],
        ),
        "For all 244 original Class-3 windows, the following table counts **available flags**, treating an uncovered window as receiving no Challenge flag. This is an operational coverage calculation, not a claim that Challenge predicted an uncovered window negative:",
        table(
            ["Threshold", "Both flag", "QDB only", "Challenge only", "Neither supplies a flag"],
            [
                [name, *d["all_class_3_flag_contingency_uncovered_supplies_no_flag"].values()]
                for name, d in rescue["primary_30s_context"].items()
            ],
        ),
        "At the frozen threshold, **6 covered Class-3 windows are missed by both models**. Another **56 QDB misses are unassessed by the primary Challenge analysis**, producing 62 original Class-3 windows with no flag from either system. The other 5 uncovered Class-3 windows were detected by QDB. This distinguishes joint model failures from absent segment coverage. Exact rescued, covered-neither and uncovered-missed window IDs are saved in the rescue JSON.",
        "**False-positive interaction on original QDB windows.** First, compare both models only on the 7,116 windows covered by a primary segment. These rates describe paired inference on the same windows. Each segment flag is copied as a contextual warning to its three members, so these counts do not imply independent observations.",
    ]
    for name, data in combinations["primary_30s_context"].items():
        parts += [
            f"Covered-window false alarms, threshold **{name}**:",
            alarm_table(data["covered_windows"]["false_positive_interaction_by_native_class"]),
        ]
    parts += [
        "For full-population operational accounting across all 7,898 windows, uncovered windows receive no additional Challenge flag. These lower full-denominator Challenge false-alarm rates must not be mistaken for measured specificity on uncovered windows."
    ]
    for name, data in combinations["primary_30s_context"].items():
        parts += [
            f"All-window flag accounting, threshold **{name}**:",
            alarm_table(data[full_key]["false_positive_interaction_by_native_class"]),
        ]
    parts += [
        "**Frozen rule simulations.** Rule A flags when QDB predicts Class 3 OR Challenge flags noisy. Rule B requires both. Rule C preserves QDB's original class and adds `Severe-noise warning / requires review` when QDB predicts 1/2 and Challenge flags noisy; it does not convert a warning into Class 3. No rule was trained, optimized or deployed. The following metrics are binary cross-dataset proxy performance, not native three-class QDB balanced accuracy.",
        "On covered windows only, both models have an output:",
    ]
    for name, data in combinations["primary_30s_context"].items():
        parts += [
            f"Covered-window rules at **{name}**:",
            metric_table(data["covered_windows"]["rule_metrics"]),
        ]
    parts += [
        "Across all original test windows, Rule A and Rule C retain QDB detections even outside primary segment coverage. Rule B cannot supply a joint flag where Challenge abstains. This explicitly specified missing-coverage behavior produces:"
    ]
    for name, data in combinations["primary_30s_context"].items():
        parts += [
            f"All-window rule/flag accounting at **{name}**:",
            metric_table(data[full_key]["rule_metrics"]),
        ]
    parts += [
        table(
            [
                "Threshold",
                "New staged warnings",
                "True C1 warnings",
                "True C2 warnings",
                "True C3 warnings",
                "QDB predicted 1",
                "QDB predicted 2",
                "Relabeled to C3",
            ],
            [
                [
                    name,
                    d[full_key]["staged_rule"]["new_warning_count"],
                    *d[full_key]["staged_rule"]["new_warning_by_true_native_class"].values(),
                    *d[full_key]["staged_rule"]["new_warning_by_QDB_predicted_class"].values(),
                    d[full_key]["staged_rule"]["automatically_reclassified_as_Class_3"],
                ]
                for name, d in combinations["primary_30s_context"].items()
            ],
        ),
        "At the frozen threshold, Rule C adds 910 contextual window warnings: 169 cover true Class-3 misses, while 741 concern true Class 1/2. It preserves all original QDB labels. Counting either an original QDB Class-3 result or a review warning gives the same binary flag-coverage metrics as OR, but the meaning of the output is different. AND has low Class-3 coverage because it is limited by QDB's small set of Class-3 predictions.",
        "**Per-subject primary results.** Counts below are 30-second segments. Subjects without a true Class-3 segment have undefined Class-3 recall, balanced accuracy and AUROC; zero false negatives there does not establish successful severe-noise detection.",
        subject_table(primary),
        "Subject 111 supplies all 61 primary Class-3 segments and all 244 original Class-3 windows; it also dominates the total test population. The high pooled Class-3 recall is therefore evidence about one severe-noise subject, not generalization across multiple severe-noise subjects.",
        "**Frozen Challenge probability distributions on primary QDB segments.** These are Challenge-calibrated noisy probabilities grouped by a different native QDB label:",
        distribution_table(primary["probability_distributions_by_native_class"]),
        "The class means increase from 1→2→3 (0.0453→0.0652→0.5945), but medians do not: the Class-2 median (0.0184) is lower than Class 1 (0.0353), while Class 3 is much higher (0.6290). The evidence supports separation of many Class-3 segments in this population, not a monotonic general-purpose quality scale. No independence-based significance test is reported because observations are clustered within three subjects and severe examples occur in only one.",
        "**Descriptive probability calibration against the proxy target.** The original Challenge Platt calibration is unchanged. The Brier score above and reliability bins below compare that noisy probability with QDB Class 3 only as a descriptive proxy analysis. They do not validate calibrated Class-3 risk. Probability intervals include their lower endpoint, exclude the upper endpoint, and include 1.0 in the final bin.",
        table(
            ["Probability bin", "Segments", "Mean Challenge noisy probability", "Observed QDB C3 fraction"],
            [
                [
                    f"{b['lower']:.1f}–{b['upper']:.1f}",
                    b["count"],
                    dec(b["mean_Challenge_noisy_probability"]),
                    dec(b["observed_QDB_class_3_fraction"]),
                ]
                for b in primary["probability_metrics"]["descriptive_proxy_reliability_bins"]
            ],
        ),
        "**OUT-OF-DOMAIN 10-SECOND STRESS TEST — secondary only.** All 7,898 original test windows are evaluated individually. For each available base SQI, median/mean/min/max/p10/p90 all collapse to that one value; fraction unavailable becomes 0 or 1. This deliberately tests aggregation-domain stress and does not replace the 30-second primary result.",
        metric_table(secondary["threshold_metrics"]),
        f"Secondary proxy AUROC = {dec(secondary['probability_metrics']['AUROC'])}; Class-3 average precision = {dec(secondary['probability_metrics']['class_3_AUPRC_average_precision'])}; descriptive proxy Brier = {dec(secondary['probability_metrics']['descriptive_proxy_Brier'])}.",
        subject_table(secondary),
        distribution_table(secondary["probability_distributions_by_native_class"]),
        table(
            [
                "Stress threshold",
                "QDB misses rescued",
                "Rescue / 231",
                "Both detect C3",
                "QDB only",
                "Challenge only",
                "Neither detects C3",
            ],
            [
                [
                    name,
                    d["challenge_rescue_count"],
                    pct(d["challenge_rescue_rate_all_QDB_misses"]),
                    *d["covered_class_3_contingency"].values(),
                ]
                for name, d in rescue["secondary_10s_stress"].items()
            ],
        ),
        "Secondary pairwise comparisons, per-subject probability metrics, false-alarm interactions and OR/AND/staged rule accounting at both thresholds are retained in the JSON artifacts. They are explicitly separated from primary 30-second contextual results.",
        "**Interpretation and whether to pursue two models.** The independent Challenge model supplies complementary information in this frozen test population: at the frozen threshold it rescues 169 previously missed windows, with 6 covered windows missed by both models. This is a measurable addition to QDB's detections, not just agreement with them. However, 56 misses lack primary Challenge coverage and 741 new warnings concern native QDB Classes 1/2. A two-model research system is worth pursuing as a separate review-warning mechanism, with its false-alert burden and coverage stated explicitly. Automatic OR-based relabeling is not established as reliable, and AND fails to recover most severe examples.",
        "The 0.5 reference point illustrates a different tradeoff (102 rescues with 139 added false warnings), but no threshold was selected or changed using this QDB evaluation. These observations should inform a separately designed future study with additional independent severe-noise subjects and realistic unlabeled segment construction, not retuning against this frozen test population.",
        "**Scientific limitations and safeguards.**\n\n"
        + "\n".join("- " + text for text in result["limitations"]),
        "**Verification and tests.** "
        + verification["backend_test_result"]
        + ". The two warnings are existing Starlette/httpx and AnyIO deprecations. Ten new evaluation tests cover boundaries/gaps/overlaps, missing-data aggregation, frozen preprocessing, uncovered-miss rescue denominators, staged-label preservation and undefined missing-class metrics. Independent verification passed:",
        "\n".join("- " + text for text in verification["checks"]),
        "No models were retrained, recalibrated, modified or overwritten. No datasets were combined, no website code was changed, and no website quality meter was enabled. All outputs are separate research evaluation artifacts.",
        "**Saved evaluation artifacts.**\n\n"
        + "\n".join(
            "- " + link(path, title)
            for title, path in (
                ("External primary/secondary metrics and compatibility audit", EXTERNAL),
                ("30-second segment predictions with member-window IDs", SEGMENT_PRED),
                ("30-second aggregate features", SEGMENT_FEATURES),
                ("All-window baseline, coverage, primary-context and stress predictions", WINDOW_PRED),
                ("Homogeneous-run and leftover audit", RUN_AUDIT),
                ("Rescue analysis and exact window IDs", RESCUE),
                ("OR, AND, staged-warning and false-positive interactions", COMBINATION),
                ("Protocol frozen before external inference", PROTOCOL),
                ("Independent verification", REPORTS / "challenge2017-on-butqdb-verification.json"),
                ("Backend test log", REPORTS / "challenge2017-on-butqdb-backend-tests.log"),
                ("Unchanged Challenge model", CHALLENGE),
                ("Unchanged QDB model", QDB),
            )
        ),
        "The evaluation can be reproduced from the existing local environment with the commands below in a separate output workspace. They refuse to overwrite completed artifacts; no original training pipeline is invoked.",
        "```powershell\n.venv/Scripts/python.exe -m research.evaluate_challenge2017_on_butqdb --stage prepare\n.venv/Scripts/python.exe -m research.evaluate_challenge2017_on_butqdb --stage evaluate\n.venv/Scripts/python.exe -m pytest -q\n.venv/Scripts/python.exe -m research.verify_challenge2017_external\n.venv/Scripts/python.exe -m research.summarize_challenge2017_external\n```",
    ]
    unchanged(protocol["protected_hashes"])
    with output.open("x", encoding="utf-8") as target:
        target.write("\n\n".join(parts) + "\n")
    print(output)


if __name__ == "__main__":
    summarize()
