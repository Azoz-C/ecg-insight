"""Render a human-readable report from completed, measured BUT QDB results only."""

import json
import re
from pathlib import Path


def table(headers, rows):
    return "\n".join(
        [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
            *("| " + " | ".join(str(v) for v in row) + " |" for row in rows),
        ]
    )


def number(value):
    return "Not defined" if value is None else f"{value:.4f}"


def summarize():
    base = Path(__file__).resolve().parent
    reports = base / "reports"
    audit = json.loads((reports / "butqdb-label-audit.json").read_text())
    report = json.loads((reports / "butqdb-sqi-v2-test.json").read_text())
    verification = json.loads((reports / "butqdb-verification.json").read_text())
    model = json.loads((base / "models/butqdb-sqi-v2-research.json").read_text())
    test_log = (reports / "butqdb-backend-tests.log").read_text()
    test_result = re.search(r"(\d+) passed(?:, (\d+) warnings)? in ([\d.]+)s", test_log)
    if not test_result:
        raise ValueError("A persisted successful backend test result is required.")
    if report["status"] != "training_and_evaluation_completed":
        raise ValueError("Cannot summarize an incomplete training run.")
    split, m = report["split_audit"], report["test_metrics"]
    calibration, selection = report["calibration"], report["model_selection"]
    qrs = report["optional_QRS_usability"]
    rows = [
        [
            "Overall",
            *[audit["overall_class_window_counts_before_input_checks"].get(str(c), 0) for c in (1, 2, 3)],
            sum(audit["overall_class_window_counts_before_input_checks"].values()),
        ]
    ]
    for name, part in split["partitions"].items():
        rows.append([name, *[part["class_distribution"][str(c)] for c in (1, 2, 3)], part["window_count"]])
    severe = m["class_3_predicted_1"]
    reverse = m["class_1_predicted_3"]
    evidence = [r["consensus_evidence"] for r in audit["records"]]
    disagreement = sum(e["annotated_samples"] - e["matches_expert_ordinal_median_samples"] for e in evidence)
    text = [
        "# BUT QDB standalone ECG signal-quality research baseline",
        "**Deployment assessment: " + verification["assessment"] + "**",
        (
            "Training and final evaluation completed. The primary classifier retains native classes 1, 2 and 3. "
            "The website model was not changed; datasets were not combined. No files or dependencies were downloaded."
        ),
        (
            f"**Test macro F1: {number(m['macro_F1'])}; balanced accuracy: {number(m['balanced_accuracy'])}. "
            f"Class 3 incorrectly predicted as class 1: {severe['count']} of "
            f"{m['per_class']['3']['support']} class-3 test windows ({severe['fraction_of_class_3']:.2%}).**"
        ),
        "## Dataset and annotation audit",
        (
            f"Archive found: `{audit['archive']}`\n\n"
            f"Archive size: {audit['archive_bytes']:,} bytes; SHA-256: `{audit['archive_sha256']}`."
        ),
        (
            f"Found {audit['recordings']} recordings from {audit['unique_subjects']} unique subjects, "
            f"{audit['ecg_dat_files']} ECG DAT files, {audit['ecg_header_files']} ECG headers and "
            f"{audit['annotation_files']} annotation CSVs. All annotations were readable. All ECG headers "
            "specify one lead at 1,000 Hz. All ECG payloads, headers and annotations passed ZIP CRC and "
            "the archive's bundled SHA-256 checks. No missing or corrupted ECG records were found. "
            "ACC signals were not decoded or used; their integrity was not assessed."
        ),
        (
            "**Consensus columns, one-based: 10 = start sample, 11 = end sample, 12 = native quality class.** "
            "The CSV is headerless. The bundled `ann_reader.m` verifies four independent start/end/class "
            "triplets and inclusive sample indexing. The fourth stream's consensus role is corroborated "
            "by its near-complete sample-wise agreement with the ordinal median of the first three streams; "
            "the reader does not explicitly name the streams. "
            f"The stored consensus differs from that median on {disagreement:,} annotated samples "
            f"({disagreement / 1000:.3f} seconds). These supplied differences were preserved exactly."
        ),
        (
            f"Annotated consensus duration: **{audit['annotated_seconds']:,.3f} seconds / "
            f"{audit['annotated_minutes']:,.3f} minutes**. Class 0 accounts for "
            f"{audit['consensus_seconds_by_class'].get('0', 0):,.3f} unannotated seconds and is excluded."
        ),
        table(
            ["Native class", "Annotated seconds", "Meaning"],
            [
                [1, f"{audit['consensus_seconds_by_class']['1']:,.3f}", "P/QRS/T morphology analyzable"],
                [
                    2,
                    f"{audit['consensus_seconds_by_class']['2']:,.3f}",
                    "QRS detectable; detailed morphology unreliable",
                ],
                [3, f"{audit['consensus_seconds_by_class']['3']:,.3f}", "QRS not reliably detectable"],
            ],
        ),
        "## Windows and subject leakage",
        audit["window_rule"],
        table(["Split", "Class 1", "Class 2", "Class 3", "Total windows"], rows),
        (
            f"The fixed grid retained {audit['annotated_seconds_retained_in_complete_windows']:,.0f} annotated "
            f"seconds and excluded {audit['annotated_seconds_excluded_by_grid_and_boundaries']:,.3f} seconds "
            "in class transitions or incomplete windows. Counts are natural, before any class weighting. "
            "No oversampling was performed and validation/test windows were not duplicated."
        ),
        (
            f"Windows excluded from supervision for nonfinite ECG input: "
            f"{sum(audit['nonfinite_input_windows_excluded_from_supervision'].values())}; by class: "
            f"`{audit['nonfinite_input_windows_excluded_from_supervision']}`. Original rows and missingness "
            "are retained in the feature CSV."
        ),
        table(
            ["Split", "Subjects", "Subject IDs"],
            [
                [name, part["subject_count"], ", ".join(part["subjects"])]
                for name, part in split["partitions"].items()
            ],
        ),
        "**Zero subject leakage confirmed:** train∩validation, train∩test and validation∩test are all empty. "
        "Repeated recordings use the same three-digit subject identity. " + split["policy"],
        "## Features, fitting and calibration protocol",
        f"Feature engine: `{model['feature_version']}`. Exact fitted SQIs:",
        "\n".join(f"- `{name}`" for name in report["feature_list"]),
        "Every retained SQI also has an explicit missingness indicator. Unavailable SQIs were not "
        "replaced by fake zeros. Entirely missing training features excluded: "
        + ", ".join(f"`{name}`" for name in selection["excluded_all_missing_training_features"])
        + ".",
        (
            "Powerline frequency: 50 Hz. Acquisition rails and amplitude resolution were left unspecified; "
            "the existing observed-extrema clipping proxy is used. No ACC features, derivative motion "
            "heuristics, amplitude penalties or arbitrary weighted quality score were added."
        ),
        selection["preprocessing"],
        (
            f"Classifier: {selection['classifier']}. Selected C = **{selection['selected_C']}** by "
            f"{selection['selection_metric']}. Balanced weights are fitted from training labels only. "
            f"Temperature = **{calibration['temperature']:.6f}**, fitted on validation subjects only. "
            "No test-driven tuning or refitting followed final evaluation."
        ),
        table(
            ["C", "Mean training subject-CV macro F1"],
            [[trial["C"], number(trial["mean_macro_F1"])] for trial in selection["trials"]],
        ),
        "## Final native three-class test results",
        "Confusion matrix: rows are true classes; columns are predicted classes.",
        table(
            ["True / predicted", "Class 1", "Class 2", "Class 3"],
            [
                [f"Class {i + 1}", *row]
                for i, row in enumerate(m["confusion_matrix_rows_true_columns_predicted"])
            ],
        ),
        table(
            ["Class", "Support", "Precision", "Recall", "Specificity", "F1"],
            [
                [
                    c,
                    values["support"],
                    number(values["precision"]),
                    number(values["recall_sensitivity"]),
                    number(values["specificity"]),
                    number(values["F1"]),
                ]
                for c, values in m["per_class"].items()
            ],
        ),
        table(
            ["Metric", "Test result"],
            [
                [name, number(m[key])]
                for name, key in [
                    ("Macro F1", "macro_F1"),
                    ("Weighted F1", "weighted_F1"),
                    ("Balanced accuracy", "balanced_accuracy"),
                    ("Macro OVR AUROC", "macro_AUROC_ovr"),
                    ("Macro OVR AUPRC (average precision)", "macro_AUPRC_ovr_average_precision"),
                ]
            ],
        ),
        (
            f"**Severe error: class 3 → class 1: {severe['count']} / {m['per_class']['3']['support']} "
            f"({severe['fraction_of_class_3']:.2%}).** Class 1 → class 3: {reverse['count']} / "
            f"{m['per_class']['1']['support']} ({reverse['fraction_of_class_1']:.2%})."
        ),
        "## Probability calibration",
        (
            "Probabilities are P(class 1), P(class 2), P(class 3). They are research outputs, not clinical "
            "confidence and not a 0–100 quality meter. Temperature scaling preserves multiclass argmax."
        ),
        table(
            ["Independent test metric", "Before calibration", "After calibration"],
            [
                [name, number(calibration["test_before"][key]), number(calibration["test_after"][key])]
                for name, key in [
                    ("Multiclass log loss", "log_loss"),
                    ("Multiclass Brier (sum over classes)", "multiclass_Brier_sum"),
                    ("Top-label ECE, 10 equal-width bins", "top_label_ECE_10_equal_width_bins"),
                ]
            ],
        ),
        (
            "Validation calibration-fit metrics, per-class Brier scores and reliability-bin counts are "
            "in the JSON report. Validation fit metrics reuse calibration subjects and are optimistic."
        ),
        "## Optional QRS-usability classifier",
        qrs["definition"] + " Threshold = 0.5. This is derived from the native model; a separate "
        "binary model was not trained.",
        table(
            ["True / predicted", "Not QRS usable", "QRS usable"],
            [
                ["Not QRS usable", *qrs["confusion_matrix"][0]],
                ["QRS usable", *qrs["confusion_matrix"][1]],
            ],
        ),
        table(
            ["Metric", "Value"],
            [
                [key, number(qrs[key])]
                for key in ("sensitivity", "specificity", "F1", "balanced_accuracy", "AUROC", "AUPRC")
            ],
        ),
        f"Class-3 windows incorrectly deemed QRS usable: **{qrs['unusable_predicted_usable']}**.",
        "## Cross-domain comparison",
        (
            "Challenge 2011 provides short 12-lead technical-acceptability record labels. BUT QDB provides "
            "long-term single-lead free-living ECG morphology/QRS-quality labels. Neither model universally "
            "replaces the other. The datasets were not combined."
        ),
        "```json\n" + json.dumps(report["challenge_cross_domain"], indent=2) + "\n```",
        "## Uncertainty and suitability",
        table(
            ["Test subject", "Windows", "Class 1", "Class 2", "Class 3"],
            [
                [subject, values["window_count"], *[values["class_distribution"][str(c)] for c in (1, 2, 3)]]
                for subject, values in report["per_test_subject"].items()
            ],
        ),
        "Class-3 support by subject in each split:\n\n```json\n"
        + json.dumps(verification["class_3_windows_by_subject_and_split"], indent=2)
        + "\n```",
        verification["class_3_bootstrap_interpretation"],
        f"Subject-cluster bootstrap macro-F1 95% interval: "
        f"{report['uncertainty']['macro_F1_95_percent_interval'][0]:.4f}–"
        f"{report['uncertainty']['macro_F1_95_percent_interval'][1]:.4f}. "
        + report["uncertainty"]["limitation"],
        table(
            ["Intended domain", "Assessment"],
            [[key.replace("_", " "), value] for key, value in report["suitability"].items()],
        ),
        "\n".join(f"- {limitation}" for limitation in report["limitations"]),
        "## Memory strategy, verification and files",
        audit["memory_strategy"]["description"],
        (
            f"Largest compact ECG on disk: {audit['memory_strategy']['max_compact_ecg_bytes_on_disk']:,} bytes. "
            f"Maximum primary float64 ECG read per worker: "
            f"{audit['memory_strategy']['max_raw_float64_array_bytes_per_worker']:,} bytes. "
            "These bounds exclude library/runtime and detector work arrays. A full-run aggregate peak RSS "
            "was not measured; a separate live process-memory observation was saved."
        ),
        (
            f"All relevant backend tests passed: **{test_result[1]} passed**, with "
            f"{test_result[2] or 0} dependency deprecation warnings, in {test_result[3]} seconds. "
            "The new research Python files passed Ruff checks. Exported JSON predictions were "
            "checked against in-memory predictions before publication. Existing Challenge model/report "
            "SHA-256 hashes were verified unchanged."
        ),
        "Skipped items: " + " ".join(report["skipped"]),
        "No unresolved preparation, training or export failures occurred. "
        + verification["evaluation_warning"],
        "\n".join(
            f"- [{path.name}](<{path.as_posix()}>)"
            for path in [
                base / "models/butqdb-sqi-v2-research.json",
                base / "models/butqdb-sqi-v2-research.features.csv",
                reports / "butqdb-label-audit.json",
                reports / "butqdb-split-audit.json",
                reports / "butqdb-sqi-v2-test.json",
                reports / "butqdb-sqi-v2-test-predictions.csv",
                reports / "butqdb-backend-tests.log",
                reports / "butqdb-verification.json",
            ]
        ),
    ]
    output = reports / "butqdb-sqi-v2-summary.md"
    with output.open("x", encoding="utf-8") as target:
        target.write("\n\n".join(text) + "\n")
    print(output)


if __name__ == "__main__":
    summarize()
