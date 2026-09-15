"""Generate a human-readable scientific report from frozen run artifacts."""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORTS = BASE / "reports"


def read(name):
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


def link(path, title=None):
    path = Path(path)
    return f"[{title or path.name}](<{path.as_posix()}>)"


def percent(value):
    return f"{value * 100:.2f}%"


def table(headers, rows):
    lines = ["| " + " | ".join(map(str, headers)) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    lines += ["| " + " | ".join(map(str, row)) + " |" for row in rows]
    return "\n".join(lines)


def summarize():
    labels = read("challenge2017-label-audit.json")
    data = read("challenge2017-dataset-audit.json")
    splits = read("challenge2017-split-audit.json")
    selection = read("challenge2017-noise-selection.json")
    report = read("challenge2017-noise-test.json")
    verification = read("challenge2017-noise-verification.json")
    protocol = read("challenge2017-noise-protocol.json")
    meta = json.loads((BASE / "models/challenge2017-noise-sqi-v1.features.metadata.json").read_text())
    model_path = BASE / "models/challenge2017-noise-sqi-v1.json"
    default = report["threshold_metrics"]["default_0_5"]
    selected = report["threshold_metrics"]["validation_selected"]
    before, after = report["calibration_before"], report["calibration_after"]
    details, state = selection["details"], selection["state"]
    qdb = read("butqdb-sqi-v2-test.json")["test_metrics"]
    paragraphs = [
        "# Challenge 2017 recording-level ECG noise detector — scientific report",
        f"Training and final test evaluation completed using authoritative REFERENCE-v3 labels. At the frozen validation-selected threshold of {state['decision_threshold']:.10f}, test noisy recall was {percent(selected['noisy_recall_sensitivity'])}, precision {percent(selected['noisy_precision'])}, and specificity {percent(selected['specificity'])}. The model missed {selected['false_negatives_noisy_missed']} of {selected['noisy']} noisy test recordings and flagged {selected['false_positives_not_noisy_flagged']} of {selected['not_noisy']} not-noisy recordings. This is a standalone research model; it has not been deployed.",
        "**Local files and deliberate label selection.** The local ZIP is `training2017.zip`. The four external references are `REFERENCE-v0.csv`, `REFERENCE-v1.csv`, `REFERENCE-v2.csv`, and `REFERENCE-v3.csv`. All contain 8,528 unique valid recording IDs and exactly cover the same ZIP recordings. Compatibility alone therefore cannot choose the reference revision.",
        labels["reference_selection_basis"] + " " + labels["provenance_verification"],
        table(
            ["Reference", "N", "A", "O", "~", "Entries"],
            [
                [r["filename"], *[r["counts"][name] for name in ("N", "A", "O", "~")], r["entries"]]
                for r in labels["all_reference_audits"]
            ],
        ),
        "The ZIP's embedded `REFERENCE.csv` is byte-identical to external v2; its original reference has the same mapping as v0. The explicitly authorized external v3 supersedes the embedded v2. Revision changes are audited below; full transition counts and changed IDs are in the label audit.",
        table(
            ["Revision", "Original-label changes", "Binary noise-target changes"],
            [
                [
                    f"{r['from_reference']} → {r['to_reference']}",
                    r["changed_recordings"],
                    r["changed_noise_targets"],
                ]
                for r in labels["revision_differences"]
            ],
        ),
        "V2→v3 changes 148 original labels: 23 changes affect the binary target (9 become noisy and 14 cease to be noisy); 125 remain within N/A/O. No duplicate IDs, missing labels, labels without recordings, recordings without labels, invalid labels or unresolved records were found. No labels were inferred and no recordings were excluded.",
        f"Archive SHA-256: `{labels['archive_sha256']}`. Authoritative v3 SHA-256: `{labels['reference_sha256']}`.",
        "**Dataset integrity and task definition.** Actual headers and MAT payloads establish 8,528 single-channel ECG recordings, all at 300 Hz, encoded as WFDB `16+24` with gain 1000/mV. ZIP member paths, manifest membership, CRCs, MAT dimensions and header/payload agreement were checked. Missing or corrupt recordings: 0. Signals were decoded directly from the ZIP, one short recording per worker, without extracting a duplicate dataset.",
        f"Durations: minimum {data['duration_seconds']['min']:.6f} s; median {data['duration_seconds']['median']:.2f} s; maximum {data['duration_seconds']['max']:.6f} s; total {data['duration_seconds']['total'] / 3600:.3f} hours. Missing input samples: {meta['nonfinite_input_samples']}; the format-16 missing sentinel is preserved as unavailable input, rather than treated as a physical voltage.",
        "The target is **1 = ~ (recording too noisy to classify)** and **0 = N+A+O (not labeled too noisy)**. There are 279 noisy and 8,249 not-noisy recordings, a noisy prevalence of 3.2716%. N/A/O are not quality grades, and this model does not diagnose rhythm. Dataset source, recording ID, sampling rate, duration and original label are preserved in the recording feature table and test predictions.",
        "**Separation and leakage control.** A seeded approximately 70/15/15 split of waveform-hash groups is stratified by the four original labels (seed 42 for test; 43 for validation). All window SQIs are aggregated before splitting, producing exactly one supervised example per recording. All pairwise recording-ID and waveform-hash intersections are empty, and the partitions cover all records. No reliable patient identity table or header field exists in these local files, so patient-level independence cannot be established.",
        "The complete feature audit found two pairs of identical ECG signals under different IDs: A00227/A01176 and A02656/A03123. All four authoritative labels are N. A dated protocol amendment was saved before fitting to keep these pairs together in both the main split and training CV. All 8,528 original recording IDs remain; there are 8,526 distinct waveform groups. Both duplicate pairs fall in training; validation and test have no exact duplicates. This adjustment uses data-integrity evidence, with no fitted-model outcomes consulted. The historical protocol is preserved and its split/CV fields are explicitly superseded by the linked amendment.",
        table(
            ["Partition", "Recordings", "N", "A", "O", "Noisy (~)", "Not noisy"],
            [
                [
                    name,
                    p["recording_count"],
                    *[p["original_label_counts"][k] for k in ("N", "A", "O")],
                    p["noisy"],
                    p["not_noisy"],
                ]
                for name, p in splits["partitions"].items()
            ],
        ),
        "**Recording-level SQI features.** " + protocol["window_rule"],
        f"The existing SQI-v2 engine produced {meta['windows']:,} windows; observed duration range {meta['observed_window_seconds']['min']:.6f}–{meta['observed_window_seconds']['max']:.6f} s. Feature version: `{meta['feature_version']}`; aggregation version: `{meta['aggregation_version']}`. "
        + protocol["aggregation_rule"],
        "Each of the 13 base feature fields contributes seven candidate summaries: `median`, `mean`, `min`, `max`, `p10`, `p90`, and `fraction_unavailable`, for 91 candidate recording columns. The table below specifies every retained and omitted column exactly: concatenate each base field, `_`, and each listed suffix. Model input order is the retained base/suffix order below, followed by a missing-value indicator for every retained column in the same order.",
    ]
    feature_rows = []
    for base in protocol["base_SQIs"]:
        retained = [s for s in protocol["summaries"] if f"{base}_{s}" in state["feature_list"]]
        omitted = [s for s in protocol["summaries"] if f"{base}_{s}" not in state["feature_list"]]
        feature_rows.append(
            [
                f"`{base}`",
                ", ".join(f"`{s}`" for s in retained) or "None",
                ", ".join(f"`{s}`" for s in omitted) or "None",
            ]
        )
    paragraphs += [
        table(["Base SQI", "Retained suffixes", "Omitted suffixes"], feature_rows),
        f"The final fit retained {len(state['feature_list'])} recording features plus {len(state['feature_list'])} explicit missingness indicators ({len(state['coefficients'])} logistic inputs). All-missing and invariant training columns are omitted; a constant observed value is retained if its missingness varies. Unavailable summaries stay missing in the saved data and are median-imputed only inside the fitted model. Medians, column eligibility, means and population standard deviations are learned exclusively from training rows, independently inside each CV fold. A zero standard deviation is mapped to scale 1.",
        "Mains frequency is not established by the local files, so `powerline_ratio` is unavailable. The existing `low_template_correlation_fraction` is unavailable because the SQI engine has no validated low-correlation cutoff. Acquisition rails/resolution are unspecified; clipping metrics retain the existing observed-extrema proxy. No arbitrary quality penalty, amplitude penalty, derivative motion detector or handmade 0–100 score was added.",
        "**Logistic regression and training-only selection.** Binary L2 logistic regression uses `lbfgs`, `max_iter=5000`, class order `[0, 1]`, and `class_weight=balanced`. Five StratifiedGroupKFold CV folds within training (shuffle=True, seed 44, waveform-hash groups) select C by mean noisy-class average precision. Each fold refits feature eligibility, imputation, missing indicators, scaling and balanced weights using only that fold's training rows. Validation/test records are never balanced, oversampled, duplicated or used in hyperparameter selection; no synthetic ECGs are used in the run.",
        table(
            ["C", "Training CV mean noisy AUPRC (AP)", "Five fold AP values"],
            [
                [r["C"], f"{r['mean_noisy_AUPRC']:.6f}", ", ".join(f"{v:.6f}" for v in r["fold_noisy_AUPRC"])]
                for r in details["cv_trials"]
            ],
        ),
        f"Selected C = {details['selected_C']}. Final training class weights: not-noisy {details['training_class_weights']['0']:.8f}, noisy {details['training_class_weights']['1']:.8f}. The final base classifier is fitted on the training partition only; validation examples are not folded into a refit.",
        f"**Calibration and operating point.** An unweighted, unregularized Platt logistic sigmoid is fitted only to validation logits and labels (`lbfgs`, `max_iter=3000`, C=∞). Exported probability is `sigmoid({state['calibration_coefficient']:.10f} × base_logit + ({state['calibration_intercept']:.10f}))`. It estimates the dataset's recording-level noisy-label probability, not clinical confidence or a universal quality score.",
        details["threshold_policy"]
        + f" Selected threshold = **{state['decision_threshold']:.10f}**. The 95% specificity constraint was recorded before model fitting as a research choice; it is not a clinically validated false-alert tolerance. The default 0.5 threshold is applied to the same calibrated probabilities.",
        table(
            ["Validation operating point", "Noisy recall", "Specificity", "Precision", "FN", "FP"],
            [
                [
                    name,
                    percent(m["noisy_recall_sensitivity"]),
                    percent(m["specificity"]),
                    percent(m["noisy_precision"]),
                    m["false_negatives_noisy_missed"],
                    m["false_positives_not_noisy_flagged"],
                ]
                for name, m in (
                    ("0.5", details["validation_default"]),
                    ("Selected", details["validation_selected"]),
                )
            ],
        ),
        f"Calibration and threshold selection reuse validation records, so these validation results are optimistic. Selection was frozen at `{selection['frozen_at']}` before final test evaluation. No test-driven threshold, calibration, feature or hyperparameter changes were made.",
        "**Untouched final test results.** All results below use the same held-out test partition and the frozen model. Rows of each confusion matrix are true classes and columns are predicted classes, both in order `[not noisy, noisy]`: `[[TN, FP], [FN, TP]]`.",
        table(
            ["Metric", "Default threshold 0.5", f"Validation-selected {state['decision_threshold']:.8f}"],
            [
                [
                    "Confusion matrix",
                    str(default["confusion_matrix_rows_true_columns_predicted"]),
                    str(selected["confusion_matrix_rows_true_columns_predicted"]),
                ],
                *[
                    [label, percent(default[key]), percent(selected[key])]
                    for label, key in (
                        ("Noisy recall / sensitivity", "noisy_recall_sensitivity"),
                        ("Noisy precision", "noisy_precision"),
                        ("Not-noisy specificity", "specificity"),
                        ("Noisy F1", "noisy_F1"),
                        ("Balanced accuracy", "balanced_accuracy"),
                    )
                ],
                [
                    "False negatives: noisy missed",
                    default["false_negatives_noisy_missed"],
                    selected["false_negatives_noisy_missed"],
                ],
                [
                    "False positives: not-noisy flagged",
                    default["false_positives_not_noisy_flagged"],
                    selected["false_positives_not_noisy_flagged"],
                ],
                [
                    "Noisy / not-noisy support",
                    f"{selected['noisy']} / {selected['not_noisy']}",
                    f"{selected['noisy']} / {selected['not_noisy']}",
                ],
            ],
        ),
        table(
            ["95% Wilson interval", "Default 0.5", "Selected"],
            [
                [
                    name,
                    "–".join(percent(v) for v in default[key]),
                    "–".join(percent(v) for v in selected[key]),
                ]
                for name, key in (
                    ("Noisy recall", "recall_Wilson_95_percent_interval"),
                    ("Specificity", "specificity_Wilson_95_percent_interval"),
                    ("Noisy precision", "precision_Wilson_95_percent_interval"),
                )
            ],
        ),
        "These intervals assume independent recordings. They do not account for unknown shared patients or quantify uncertainty from choosing a training split.",
        table(
            ["Threshold-independent test measure", "Before calibration", "After validation-only calibration"],
            [
                [name, f"{before[key]:.8f}", f"{after[key]:.8f}"]
                for name, key in (
                    ("AUROC", "AUROC"),
                    ("Noisy AUPRC (average precision)", "noisy_AUPRC_average_precision"),
                    ("Brier score", "Brier_score"),
                    ("Log loss", "log_loss"),
                    ("ECE, 10 equal-width probability bins", "ECE_10_equal_width_probability_bins"),
                    ("Noisy prevalence / random-ranking AP reference", "noisy_prevalence"),
                )
            ],
        ),
        "AUPRC is computed as average precision, not trapezoidal PR area. Brier score and log loss assess probability predictions; ECE depends on binning and can look small when the negative class dominates. Reliability bins with few noisy examples remain uncertain. The calibrated test reliability table follows (lower boundary included; upper boundary excluded except 1.0).",
        table(
            [
                "Probability interval",
                "Records",
                "Mean predicted noisy probability",
                "Observed noisy fraction",
            ],
            [
                [
                    f"{r['lower']:.1f}–{r['upper']:.1f}",
                    r["count"],
                    f"{r['mean_noisy_probability']:.6f}",
                    f"{r['observed_noisy_fraction']:.6f}",
                ]
                for r in after["reliability_bins"]
            ],
        ),
        "**False alerts and missed noisy recordings.** The negative-label breakdown below is an error audit only; N/A/O remain a single negative target and are not quality grades or rhythm predictions.",
        table(
            ["Original negative label", "Test recordings", "FP at 0.5", "FP at selected threshold"],
            [
                [
                    name,
                    report["negative_original_label_breakdown"]["validation_selected"][name]["recordings"],
                    report["negative_original_label_breakdown"]["default_0_5"][name]["false_positive_count"],
                    report["negative_original_label_breakdown"]["validation_selected"][name][
                        "false_positive_count"
                    ],
                ]
                for name in ("N", "A", "O")
            ],
        ),
        "Selected-threshold false-negative recording IDs: "
        + ", ".join(
            f"`{rid}`"
            for rid in report["error_recording_ids"]["validation_selected"]["false_negative_recordings"]
        )
        + ". All false-positive and false-negative IDs at both thresholds, plus per-record test probabilities, are saved in the linked JSON report and prediction table.",
        f"**Relation to the BUT QDB result.** The unchanged BUT QDB model detected {qdb['confusion_matrix_rows_true_columns_predicted'][2][2]} of {qdb['per_class']['3']['support']} true Class-3 test windows (recall {percent(qdb['per_class']['3']['recall_sensitivity'])}). BUT QDB Class 3 means QRS complexes are not reliably detectable; Challenge 2017 ~ means the recording is too noisy to classify. These targets are related but not identical, and their window/recording units and acquisition domains differ. This is a conceptual comparison, not a head-to-head benchmark. No datasets were combined, no QDB model was altered, and Challenge 2017 performance does not automatically establish a remedy for QDB Class-3 failures.",
        f"**Usefulness for a later combined system.** These results are promising enough to justify evaluating this model as an additional noise detector: test AUROC is {after['AUROC']:.4f} and noisy average precision is {after['noisy_AUPRC_average_precision']:.4f}, against noisy prevalence {after['noisy_prevalence']:.4f}. Lowering the operating threshold according to validation increased test detection from {default['noisy'] - default['false_negatives_noisy_missed']} to {selected['noisy'] - selected['false_negatives_noisy_missed']} of {selected['noisy']} noisy recordings, while false alerts rose from {default['false_positives_not_noisy_flagged']} to {selected['false_positives_not_noisy_flagged']}. At the selected threshold, about one in five noisy recordings is still missed and about three in five flags are false positives. This supports a subsequent independent, target-aligned cross-dataset evaluation before any combination with the QDB system; it does not establish a reliable safety gate or readiness for website deployment.",
        "**Scientific limitations.** "
        + " ".join(report["limitations"])
        + " The calibration subset contains only 42 noisy recordings. The C search is a small predeclared baseline grid, not an exhaustive search for the best possible model. The final test was not used to expand that grid or improve the reported operating point.",
        "**Reproducibility and checks.** "
        + verification["backend_test_result"]
        + ". The warnings concern existing Starlette/httpx and AnyIO deprecations. New pipeline tests cover window coverage, unavailable feature aggregation, MAT calibration and missing samples, duplicate/mismatched labels, split leakage, training-only preprocessing, threshold policy and positive-class confusion counts. Independent artifact verification status: **"
        + verification["status"]
        + "**.",
        "\n".join("- " + check for check in verification["checks"]),
        "The model, earlier 2011/QDB models and reports, and application-source hashes were verified. No website integration, deployment or universal 0–100 meter was enabled. The JSON stores ordered features, imputation, means/scales, weights/intercept, calibration coefficients, threshold, provenance and evaluation metadata. The independent verifier replays it without refitting.",
        "Run from the backend directory with its existing local environment. These commands refuse to overwrite prior run artifacts; use a separately named output set for a future independent experiment. Do not rerun selection based on this test result.",
        "```powershell\n.venv/Scripts/python.exe -m research.run_challenge2017_noise --stage features --workers 4\n.venv/Scripts/python.exe -m research.run_challenge2017_noise --stage select\n.venv/Scripts/python.exe -m research.run_challenge2017_noise --stage evaluate\n.venv/Scripts/python.exe -m pytest -q\n.venv/Scripts/python.exe -m research.verify_challenge2017_noise\n.venv/Scripts/python.exe -m research.summarize_challenge2017_noise\n```",
        "**Saved artifacts.**\n\n"
        + "\n".join(
            "- " + link(path, title)
            for title, path in (
                ("Standalone Challenge 2017 model", model_path),
                ("Final test results and error IDs", REPORTS / "challenge2017-noise-test.json"),
                ("Per-record test probabilities", REPORTS / "challenge2017-noise-test-predictions.csv"),
                (
                    "Authoritative label audit and all revision differences",
                    REPORTS / "challenge2017-label-audit.json",
                ),
                ("Split audit with all recording IDs", REPORTS / "challenge2017-split-audit.json"),
                ("Predeclared protocol", REPORTS / "challenge2017-noise-protocol.json"),
                (
                    "Grouping amendment saved before fitting",
                    REPORTS / "challenge2017-noise-grouping-amendment.json",
                ),
                (
                    "Frozen training CV, calibration and threshold selection",
                    REPORTS / "challenge2017-noise-selection.json",
                ),
                ("Recording feature table", BASE / "models/challenge2017-noise-sqi-v1.features.csv"),
                ("Unlabeled window SQI diagnostics", BASE / "models/challenge2017-noise-sqi-v1.windows.csv"),
                ("Dataset/header audit", REPORTS / "challenge2017-dataset-audit.json"),
                ("Independent verification", REPORTS / "challenge2017-noise-verification.json"),
                ("Full backend test log", REPORTS / "challenge2017-backend-tests.log"),
            )
        ),
        f"Model SHA-256: `{verification['model_sha256']}`. Final test report SHA-256: `{verification['test_report_sha256']}`.",
    ]
    output = REPORTS / "challenge2017-noise-summary.md"
    output.write_text("\n\n".join(paragraphs) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    summarize()
