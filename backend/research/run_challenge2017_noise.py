"""Offline standalone Challenge 2017 noise model; authoritative external v3 labels.

Run from backend: .venv/Scripts/python -m research.run_challenge2017_noise --stage all
Features are recording aggregates, never independently labeled windows.
"""

import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import wfdb

from app.quality.common import FEATURE_VERSION
from app.quality.features import FEATURE_NAMES
from research.challenge2017_data import (
    AGGREGATION_VERSION,
    CONFIG,
    DATASET,
    EXPECTED_LABELS,
    RECORD_FEATURES,
    SUMMARIES,
    audit_archive,
    initialize_worker,
    label_counts,
    read_reference,
    recording_features,
)
from research.challenge2017_model import (
    C_GRID,
    MIN_VALIDATION_SPECIFICITY,
    SEED,
    calibration_metrics,
    classification_metrics,
    fit_and_select,
    partition,
    probability,
)
from research.prepare_butqdb import sha256_file, write_json_new

BASE = Path(__file__).resolve().parent
REPORTS = BASE / "reports"
ROOT = BASE.parent / "training3"
FEATURES = BASE / "models/challenge2017-noise-sqi-v1.features.csv"
WINDOWS = BASE / "models/challenge2017-noise-sqi-v1.windows.csv"
META = FEATURES.with_suffix(".metadata.json")
MODEL = BASE / "models/challenge2017-noise-sqi-v1.json"
PROTOCOL = REPORTS / "challenge2017-noise-protocol.json"
GROUPING_AMENDMENT = REPORTS / "challenge2017-noise-grouping-amendment.json"
LABEL_AUDIT = REPORTS / "challenge2017-label-audit.json"
SPLIT_AUDIT = REPORTS / "challenge2017-split-audit.json"
SELECTION = REPORTS / "challenge2017-noise-selection.json"
TEST = REPORTS / "challenge2017-noise-test.json"
PREDICTIONS = REPORTS / "challenge2017-noise-test-predictions.csv"


def protected_hashes():
    paths = [
        BASE / "models/challenge2011-sqi-v2-research.json",
        BASE / "models/butqdb-sqi-v2-research.json",
        REPORTS / "challenge2011-sqi-v2-test.json",
        REPORTS / "butqdb-sqi-v2-test.json",
    ]
    paths.extend(sorted((BASE.parent / "app").rglob("*.py")))
    return {str(path): sha256_file(path) for path in paths}


def assert_protected(expected):
    if protected_hashes() != expected:
        raise ValueError("A protected existing model, report or application source changed.")


def require_absent(paths):
    for path in paths:
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite a prior run: {path}")


def prepare(workers=4):
    require_absent((FEATURES, WINDOWS, META, PROTOCOL, LABEL_AUDIT, MODEL))
    started = time.perf_counter()
    protected = protected_hashes()
    preflight_path = REPORTS / "challenge2017-reference-preflight.json"
    preflight = json.loads(preflight_path.read_text())
    archive, reference = ROOT / "training2017.zip", ROOT / "REFERENCE-v3.csv"
    archive_hash, reference_hash = sha256_file(archive), sha256_file(reference)
    if archive_hash != preflight["archive_sha256"]:
        raise ValueError("Archive changed since integrity/reference audit.")
    previous = next(r for r in preflight["references"] if r["filename"] == reference.name)
    if reference_hash != previous["sha256"]:
        raise ValueError("Authoritative v3 file changed since reference audit.")
    labels = read_reference(reference)
    ids = audit_archive(archive)
    if set(labels) != set(ids) or label_counts(labels.values()) != EXPECTED_LABELS:
        raise ValueError("Authoritative v3 coverage/counts differ from the confirmed source.")
    write_json_new(
        LABEL_AUDIT,
        {
            "dataset_source": DATASET,
            "status": "authoritative_reference_selected",
            "archive": str(archive),
            "archive_sha256": archive_hash,
            "reference": str(reference),
            "reference_sha256": reference_hash,
            "reference_selection_basis": "The user verified official PhysioNet Challenge 2017 sources and explicitly designated REFERENCE-v3 as the revised/final reference released after the Challenge. Selected deliberately on that authority, not merely because v3 has the highest filename version.",
            "provenance_verification": "User-confirmed official provenance; this offline run performed no internet access or downloads.",
            "original_label_counts": label_counts(labels.values()),
            "noisy": 279,
            "not_noisy": 8249,
            "recordings": len(ids),
            "duplicate_ids": [],
            "missing_labels": [],
            "labels_without_recordings": [],
            "recordings_without_labels": [],
            "unresolved_records": [],
            "binary_mapping": {"~": 1, "N": 0, "A": 0, "O": 0},
            "label_scope": "Recording-level too-noisy-to-classify label; N/A/O are not quality grades; no window targets.",
            "local_reference_files": preflight["local_reference_files"],
            "all_reference_audits": preflight["references"],
            "revision_differences": preflight["revision_differences"],
            "earlier_reference_preflight": str(preflight_path),
            "preflight_sha256": sha256_file(preflight_path),
            "embedded_reference": "Byte-identical to external v2; external v3 intentionally supersedes it.",
            "recorded_at": datetime.now(UTC).isoformat(),
        },
    )
    protocol = {
        "dataset_source": DATASET,
        "created_before_fitting": datetime.now(UTC).isoformat(),
        "feature_version": FEATURE_VERSION,
        "aggregation_version": AGGREGATION_VERSION,
        "quality_config": CONFIG.model_dump(),
        "base_SQIs": FEATURE_NAMES,
        "summaries": SUMMARIES,
        "window_rule": "Partition each entire recording into ceil(duration/10) equal, contiguous, nonoverlapping windows, each 5–10 s, differing by at most one sample. No discarded tail; no labels or model probabilities assigned to windows.",
        "aggregation_rule": "Median, unweighted mean, min, max, linear 10th/90th percentiles of finite available window SQIs, plus fraction unavailable. All-unavailable value summaries remain missing. Exactly one labeled feature vector per recording.",
        "powerline_policy": "Frequency is not established in the local metadata; leave powerline_ratio unavailable. No assumed mains frequency.",
        "split": "70/15/15 by recording, stratified on N/A/O/~; no reliable subject IDs available",
        "seed": SEED,
        "training_C_grid": C_GRID,
        "training_CV": "5-fold stratified recording-level CV",
        "selection_objective": "Mean noisy-class AUPRC (average precision) across training CV folds",
        "class_balance": "Balanced weights inside each training fit; no oversampling or synthetic signals",
        "calibration": "Unweighted unregularized Platt sigmoid fitted only on validation logits/labels",
        "threshold_rule": "Maximize validation noisy recall subject to specificity >=0.95; ties favor higher specificity, then higher threshold",
        "minimum_validation_specificity": MIN_VALIDATION_SPECIFICITY,
        "test_policy": "Evaluate default 0.5 and the frozen validation-selected threshold only after all fitting/selection completes; no test-driven retuning",
        "protected_hashes": protected,
    }
    write_json_new(PROTOCOL, protocol)
    print(
        json.dumps(
            {
                "reference": str(reference),
                "original_labels": EXPECTED_LABELS,
                "noisy": 279,
                "not_noisy": 8249,
                "recordings": len(ids),
            }
        ),
        flush=True,
    )
    FEATURES.parent.mkdir(parents=True, exist_ok=True)
    partial_features, partial_windows = (
        FEATURES.with_suffix(".csv.partial"),
        WINDOWS.with_suffix(".csv.partial"),
    )
    groups = defaultdict(list)
    missing = Counter()
    windows_total = nonfinite_total = finished = 0
    minimum_window, maximum_window = float("inf"), 0
    with (
        partial_features.open("x", newline="", encoding="utf-8") as records_output,
        partial_windows.open("x", newline="", encoding="utf-8") as windows_output,
    ):
        record_writer = None
        window_writer = csv.DictWriter(
            windows_output,
            fieldnames=[
                "recording_id",
                "start_sample",
                "end_sample",
                "sampling_rate",
                "feature_version",
                *FEATURE_NAMES,
            ],
        )
        window_writer.writeheader()
        with ProcessPoolExecutor(
            max_workers=workers, initializer=initialize_worker, initargs=(str(archive),)
        ) as pool:
            for row, windows in pool.map(recording_features, ids, chunksize=8):
                rid = row["recording_id"]
                row.update(original_label=labels[rid], noisy_target=int(labels[rid] == "~"))
                if record_writer is None:
                    record_writer = csv.DictWriter(records_output, fieldnames=list(row))
                    record_writer.writeheader()
                record_writer.writerow(row)
                window_writer.writerows(windows)
                groups[row["waveform_sha256"]].append(rid)
                nonfinite_total += row["nonfinite_input_samples"]
                windows_total += len(windows)
                for name in RECORD_FEATURES:
                    missing[name] += row[name] is None
                durations = [(w["end_sample"] - w["start_sample"]) / w["sampling_rate"] for w in windows]
                minimum_window = min(minimum_window, min(durations))
                maximum_window = max(maximum_window, max(durations))
                finished += 1
                if finished % 128 == 0 or finished == len(ids):
                    records_output.flush()
                    windows_output.flush()
                    print(
                        f"FEATURE_PROGRESS {finished}/{len(ids)} recordings; {windows_total} windows; elapsed={time.perf_counter() - started:.1f}s",
                        flush=True,
                    )
    if sha256_file(archive) != archive_hash or sha256_file(reference) != reference_hash:
        raise ValueError("Source archive/reference changed during extraction.")
    assert_protected(protected)
    partial_features.rename(FEATURES)
    partial_windows.rename(WINDOWS)
    write_json_new(
        META,
        {
            "dataset_source": DATASET,
            "feature_version": FEATURE_VERSION,
            "aggregation_version": AGGREGATION_VERSION,
            "quality_config": CONFIG.model_dump(),
            "recordings": finished,
            "windows": windows_total,
            "observed_window_seconds": {"min": minimum_window, "max": maximum_window},
            "feature_file_sha256": sha256_file(FEATURES),
            "window_file_sha256": sha256_file(WINDOWS),
            "label_audit_sha256": sha256_file(LABEL_AUDIT),
            "protocol_sha256": sha256_file(PROTOCOL),
            "original_label_counts": EXPECTED_LABELS,
            "candidate_recording_features": RECORD_FEATURES,
            "unavailable_recording_feature_counts": dict(missing),
            "nonfinite_input_samples": nonfinite_total,
            "duplicate_waveform_groups": [rids for rids in groups.values() if len(rids) > 1],
            "integrity": "All ECG headers and MAT payloads reread with ZIP CRC verification; each MAT shape checked against its header; no corrupt records skipped.",
            "workers": workers,
            "memory_strategy": "Read/decode one <=61-second MAT recording per worker directly from the ZIP; extract SQIs per window; append recording aggregates and unlabeled window diagnostics. No extracted dataset copy or full dataset signal array.",
            "elapsed_seconds": time.perf_counter() - started,
            "protected_hashes": protected,
            "feature_engine_source_hashes": {
                str(p): sha256_file(p) for p in sorted((BASE.parent / "app/quality").glob("*.py"))
            },
        },
    )


def read_prepared():
    meta = json.loads(META.read_text())
    for path, key in (
        (FEATURES, "feature_file_sha256"),
        (WINDOWS, "window_file_sha256"),
        (LABEL_AUDIT, "label_audit_sha256"),
        (PROTOCOL, "protocol_sha256"),
    ):
        if sha256_file(path) != meta[key]:
            raise ValueError(f"Prepared input changed: {path}")
    if meta["feature_version"] != FEATURE_VERSION or meta["quality_config"] != CONFIG.model_dump():
        raise ValueError("SQI feature/config mismatch.")
    assert_protected(meta["protected_hashes"])
    frame = pd.read_csv(FEATURES, dtype={"recording_id": str, "original_label": str, "waveform_sha256": str})
    labels = read_reference(ROOT / "REFERENCE-v3.csv")
    if (
        set(frame.dataset_source) != {DATASET}
        or dict(zip(frame.recording_id, frame.original_label, strict=True)) != labels
    ):
        raise ValueError("Prepared recording labels/source do not match authoritative v3.")
    return frame, meta


def select():
    require_absent((SELECTION, SPLIT_AUDIT, TEST, MODEL, GROUPING_AMENDMENT))
    frame, meta = read_prepared()
    write_json_new(
        GROUPING_AMENDMENT,
        {
            "created_before_fitting": datetime.now(UTC).isoformat(),
            "original_protocol_sha256": sha256_file(PROTOCOL),
            "feature_file_sha256": meta["feature_file_sha256"],
            "reason": "The complete waveform audit found two identical-signal pairs under distinct original recording IDs. All four labels are N. Retain all 8528 original recordings while preventing identical-signal leakage.",
            "duplicate_groups": meta["duplicate_waveform_groups"],
            "supersedes": ["split", "training_CV"],
            "split": "Approximately 70/15/15 split of unique waveform-hash groups, stratified by original N/A/O/~ labels, seeds 42 and 43; identical recordings remain together.",
            "training_CV": "Five StratifiedGroupKFold folds, shuffle=True, seed 44, grouped by waveform hash within training only.",
            "label_policy": "Keep authoritative v3 recording labels unchanged; conflicting labels within any identical-waveform group block training.",
            "patient_identity": "Waveform grouping prevents exact-signal duplication leakage; it does not establish patient identity.",
            "other_choices": "Class balancing, features, calibration, C grid, threshold rule and untouched test policy unchanged. No fitting or outcome-driven selection preceded this amendment.",
        },
    )
    split, audit = partition(frame)
    write_json_new(SPLIT_AUDIT, audit)
    print(
        json.dumps(
            {
                name: {k: v for k, v in part.items() if k != "recordings"}
                for name, part in audit["partitions"].items()
            },
            indent=2,
        ),
        flush=True,
    )
    state, details = fit_and_select(frame.iloc[split["train"]], frame.iloc[split["validation"]])
    write_json_new(
        SELECTION,
        {
            "status": "frozen_before_final_test_evaluation",
            "state": state,
            "details": details,
            "feature_file_sha256": meta["feature_file_sha256"],
            "split_audit_sha256": sha256_file(SPLIT_AUDIT),
            "grouping_amendment_sha256": sha256_file(GROUPING_AMENDMENT),
            "frozen_at": datetime.now(UTC).isoformat(),
        },
    )
    print(
        f"SELECTION_FROZEN C={details['selected_C']} threshold={state['decision_threshold']:.8f}", flush=True
    )


def evaluate():
    require_absent((MODEL, TEST, PREDICTIONS))
    frame, meta = read_prepared()
    selection, audit = json.loads(SELECTION.read_text()), json.loads(SPLIT_AUDIT.read_text())
    if selection["feature_file_sha256"] != meta["feature_file_sha256"] or selection[
        "split_audit_sha256"
    ] != sha256_file(SPLIT_AUDIT):
        raise ValueError("Inputs changed after frozen selection.")
    state = selection["state"]
    if selection["grouping_amendment_sha256"] != sha256_file(GROUPING_AMENDMENT):
        raise ValueError("Grouping protocol changed after frozen selection.")
    test_ids = set(audit["partitions"]["test"]["recordings"])
    if test_ids & set(
        audit["partitions"]["train"]["recordings"] + audit["partitions"]["validation"]["recordings"]
    ):
        raise ValueError("Recording leakage in saved splits.")
    held = frame[frame.recording_id.isin(test_ids)]
    y = held.noisy_target.to_numpy(int)
    p, uncalibrated = probability(held, state), probability(held, state, calibrated=False)
    thresholds = {"default_0_5": 0.5, "validation_selected": state["decision_threshold"]}
    metrics = {name: classification_metrics(y, p, threshold) for name, threshold in thresholds.items()}
    negative_breakdown = {
        name: {
            label: {
                "recordings": int((held.original_label == label).sum()),
                "false_positive_count": int(np.sum((held.original_label == label) & (p >= threshold))),
            }
            for label in ("N", "A", "O")
        }
        for name, threshold in thresholds.items()
    }
    error_ids = {
        name: {
            "false_negative_recordings": held.loc[(y == 1) & (p < threshold), "recording_id"].tolist(),
            "false_positive_recordings": held.loc[(y == 0) & (p >= threshold), "recording_id"].tolist(),
        }
        for name, threshold in thresholds.items()
    }
    limitations = [
        "Recording-level labels only: the output is not a window-level quality prediction or rhythm diagnosis.",
        "No reliable patient identifiers: zero recording leakage is verified, but patient-level independence cannot be established.",
        "Only 279 noisy recordings overall; the held-out noisy subset is small. Wilson intervals assume independent recordings and cannot account for unknown shared patients or duplicate recordings. Two exact-signal N pairs are retained but grouped within splits and CV.",
        "Calibration and threshold selection reuse validation recordings, so validation metrics are optimistic; final test is independent of both fitting steps.",
        "The >=95% specificity rule is a predeclared research operating-point choice, not a clinically validated false-alert tolerance; test specificity may differ.",
        "Labels were revised after the Challenge. V3 was explicitly selected on user-confirmed official provenance, with earlier disagreements audited; no labels were inferred.",
        "Powerline frequency and acquisition rails/resolution are unspecified. Mains SQI is unavailable; clipping uses the existing observed-extrema proxy.",
        "One dataset/acquisition domain: generic uploads, other wearables, 12-lead ECG and universal quality assessment are not validated.",
        "Noisy (~), meaning too noisy to classify a recording, is related to but not identical to BUT QDB Class 3 (QRS not reliably detectable). No automatic cross-dataset equivalence or fix is established.",
        "Class balancing and calibration do not guarantee transfer across devices, populations, rhythms, or recording durations.",
    ]
    report = {
        "status": "training_and_evaluation_completed",
        "dataset_source": DATASET,
        "target": {
            "positive": "~: noisy / too noisy to classify",
            "negative": "N+A+O: not labeled too noisy; not quality grades",
        },
        "evaluation_unit": "One feature vector and one probability per labeled recording",
        "test_recordings": len(held),
        "original_test_label_counts": label_counts(held.original_label),
        "threshold_metrics": metrics,
        "calibration_before": calibration_metrics(y, uncalibrated),
        "calibration_after": calibration_metrics(y, p),
        "negative_original_label_breakdown": negative_breakdown,
        "error_recording_ids": error_ids,
        "split_audit_path": str(SPLIT_AUDIT),
        "selection_path": str(SELECTION),
        "selection_sha256": sha256_file(SELECTION),
        "grouping_amendment_sha256": sha256_file(GROUPING_AMENDMENT),
        "feature_list": state["feature_list"],
        "base_feature_version": FEATURE_VERSION,
        "aggregation_version": AGGREGATION_VERSION,
        "limitations": limitations,
        "BUT_QDB_comparison": {
            "QDB_Class_3": "QRS not reliably detectable",
            "Challenge_2017_noisy": "Recording too noisy to classify",
            "QDB_model_altered": False,
            "datasets_combined": False,
            "cross_domain_accuracy_claimed": False,
            "interpretation": "An additional detector for a different recording-level target; evidence of Challenge-2017 noisy detection does not establish a solution for BUT QDB Class-3 failures.",
        },
        "deployment_enabled": False,
        "website_changed": False,
        "universal_quality_meter_enabled": False,
        "protected_hashes_verified": meta["protected_hashes"],
        "skipped": [
            "Patient-level grouping: reliable patient identifiers are absent.",
            "Powerline SQI: mains frequency is unspecified.",
            "Window-level supervised quality predictions: no window ground truth.",
            "Cross-domain equivalence testing, dataset merging and website deployment: outside this run.",
        ],
    }
    artifact = {
        "artifact_type": "challenge2017_recording_noise_logistic_research",
        "schema_version": 1,
        "feature_version": FEATURE_VERSION,
        "aggregation_version": AGGREGATION_VERSION,
        **state,
        "metadata": {
            "dataset_source": DATASET,
            "target_positive": "~",
            "target_negative": ["N", "A", "O"],
            "label_scope": "recording",
            "reference_file": str(ROOT / "REFERENCE-v3.csv"),
            "reference_selection_basis": json.loads(LABEL_AUDIT.read_text())["reference_selection_basis"],
            "quality_config": CONFIG.model_dump(),
            "model_type": "L2 logistic regression",
            "C": selection["details"]["selected_C"],
            "class_weight": "balanced during training only",
            "calibration_method": "validation-only Platt sigmoid",
            "threshold_policy": selection["details"]["threshold_policy"],
            "feature_file_sha256": meta["feature_file_sha256"],
            "label_audit_sha256": meta["label_audit_sha256"],
            "split_audit_sha256": sha256_file(SPLIT_AUDIT),
            "selection_sha256": sha256_file(SELECTION),
            "grouping_amendment_sha256": sha256_file(GROUPING_AMENDMENT),
            "training_date": datetime.now(UTC).isoformat(),
            "sklearn_version": sklearn.__version__,
            "wfdb_version": wfdb.__version__,
            "test_metrics": metrics,
            "test_report": str(TEST),
            "deployment_enabled": False,
            "probability_meaning": "Research estimate of recording-level noisy-label probability, not clinical confidence or a 0-100 quality score",
            "limitations": limitations,
        },
    }
    decoded = json.loads(json.dumps(artifact, allow_nan=False))
    if not np.allclose(probability(held, decoded), p, rtol=0, atol=1e-14):
        raise ValueError("Exported JSON probability replay failed.")
    assert_protected(meta["protected_hashes"])
    predictions = held[
        ["dataset_source", "recording_id", "sampling_rate", "duration", "original_label", "noisy_target"]
    ].copy()
    predictions["noisy_probability"] = p
    predictions["predicted_noisy_default_0_5"] = (p >= 0.5).astype(int)
    predictions["predicted_noisy_validation_selected"] = (p >= state["decision_threshold"]).astype(int)
    predictions.to_csv(PREDICTIONS, index=False, mode="x")
    report["test_predictions_sha256"] = sha256_file(PREDICTIONS)
    write_json_new(TEST, report)
    # Publish only after successful training, calibration, test evaluation and replay.
    temporary = MODEL.with_suffix(".json.partial")
    write_json_new(temporary, decoded)
    temporary.rename(MODEL)
    print(
        json.dumps(
            {"threshold_metrics": metrics, "calibration_after": report["calibration_after"]}, indent=2
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["all", "features", "select", "evaluate"], default="all")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    if args.stage in ("all", "features"):
        prepare(args.workers)
    if args.stage in ("all", "select"):
        select()
    if args.stage in ("all", "evaluate"):
        evaluate()
