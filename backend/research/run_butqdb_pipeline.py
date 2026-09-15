"""Run offline BUT QDB preparation/training/evaluation, with separate research outputs.

From backend: .venv/Scripts/python -m research.run_butqdb_pipeline --stage all
Stages features/train permit resuming from verified features without rereading ECG.
"""

import argparse
import csv
import json
import os
import platform
import tempfile
import time
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import wfdb
from scipy.special import expit

from app.models import QualityConfig
from app.quality.common import FEATURE_VERSION
from app.quality.features import FEATURE_NAMES, extract_features
from research.butqdb_model import (
    calibration_metrics,
    clustered_uncertainty,
    metrics,
    partition,
    probabilities,
    qrs_usability,
    select_and_calibrate,
)
from research.prepare_butqdb import discover_archive, inventory, pack_record, sha256_file, write_json_new

BASE = Path(__file__).resolve().parent
MODEL = BASE / "models/butqdb-sqi-v2-research.json"
FEATURES = BASE / "models/butqdb-sqi-v2-research.features.csv"
META = FEATURES.with_suffix(".metadata.json")
LABEL_AUDIT = BASE / "reports/butqdb-label-audit.json"
SPLIT_AUDIT = BASE / "reports/butqdb-split-audit.json"
TEST_REPORT = BASE / "reports/butqdb-sqi-v2-test.json"
CONFIG = QualityConfig(window_seconds=10, powerline_frequency=50)
FIELDS = [
    "dataset_source",
    "subject_id",
    "recording_id",
    "start_sample",
    "end_sample",
    "start_time",
    "end_time",
    "sampling_rate",
    "quality_class",
    "feature_version",
    "input_finite",
    *FEATURE_NAMES,
]


def feature_batch(task):
    base, rid, first, windows = task
    rows = []
    # Each worker reads at most 32 contiguous windows from compact temporary ECG.
    signal = wfdb.rdrecord(
        str(base), sampfrom=first * 10000, sampto=(first + len(windows)) * 10000, channels=[0], physical=True
    ).p_signal[:, 0]
    for offset, (start, end, label) in enumerate(windows):
        raw = signal[offset * 10000 : (offset + 1) * 10000]
        values = extract_features(raw, 1000, CONFIG)
        row = {
            "dataset_source": "BUT_QDB",
            "subject_id": rid[:3],
            "recording_id": rid,
            "start_sample": start,
            "end_sample": end,
            "start_time": start / 1000,
            "end_time": end / 1000,
            "sampling_rate": 1000,
            "quality_class": label,
            "feature_version": FEATURE_VERSION,
            "input_finite": bool(np.isfinite(raw).all()),
        }
        row.update({name: values[name].value if values[name].available else None for name in FEATURE_NAMES})
        rows.append(row)
    return rows


def protected_hashes():
    paths = [
        BASE / "models/challenge2011-sqi-v2-research.json",
        BASE / "reports/challenge2011-sqi-v2-test.json",
    ]
    return {str(p): sha256_file(p) for p in paths if p.exists()}


def prepare(root, workers):
    for p in (FEATURES, META, LABEL_AUDIT):
        if p.exists():
            raise FileExistsError(f"Refusing to overwrite prior preparation: {p}")
    start = time.perf_counter()
    protected = protected_hashes()
    archive_path = discover_archive(root)
    records, audit = inventory(archive_path)
    all_counts, all_samples = Counter(), Counter()
    for r in records:
        all_counts.update(r["class_window_counts"])
        all_samples.update(r["class_samples"])
    audit["overall_class_window_counts_before_input_checks"] = dict(all_counts)
    audit["consensus_seconds_by_class"] = {
        str(c): samples / 1000 for c, samples in sorted(all_samples.items())
    }
    audit["annotated_seconds"] = sum(v for c, v in all_samples.items() if c != 0) / 1000
    audit["annotated_minutes"] = audit["annotated_seconds"] / 60
    audit["annotated_seconds_retained_in_complete_windows"] = 10 * sum(all_counts.values())
    audit["annotated_seconds_excluded_by_grid_and_boundaries"] = audit["annotated_seconds"] - 10 * sum(
        all_counts.values()
    )
    print(
        json.dumps(
            {
                "phase": "label_audit",
                "records": len(records),
                "subjects": audit["unique_subjects"],
                "natural_window_counts": dict(all_counts),
                "annotated_seconds": audit["annotated_seconds"],
            }
        ),
        flush=True,
    )
    FEATURES.parent.mkdir(parents=True, exist_ok=True)
    partial = FEATURES.with_suffix(".csv.partial")
    counts, missing, excluded = Counter(), Counter(), Counter()
    max_compact = finished = 0
    # One compact record at a time. At most 257 MB on disk for this dataset;
    # never a duplicated multi-GB archive extraction. TemporaryDirectory removes
    # only its own generated children, preserving the source archive.
    with tempfile.TemporaryDirectory(prefix="butqdb-", dir=FEATURES.parent) as scratch:
        if Path(scratch).resolve().parent != FEATURES.parent.resolve():
            raise ValueError("Temporary extraction directory must stay inside the research models workspace.")
        with (
            zipfile.ZipFile(archive_path) as archive,
            partial.open("x", newline="", encoding="utf-8") as output,
        ):
            writer = csv.DictWriter(output, fieldnames=FIELDS)
            writer.writeheader()
            with ProcessPoolExecutor(max_workers=workers) as pool:
                for r in records:
                    base, retained = pack_record(archive, r, scratch)
                    max_compact = max(max_compact, retained)
                    print(
                        f"CRC/SHA256 verified {r['recording_id']}; extracting {len(r['windows'])} windows.",
                        flush=True,
                    )
                    tasks = [
                        (str(base), r["recording_id"], first, r["windows"][first : first + 32])
                        for first in range(0, len(r["windows"]), 32)
                    ]
                    for rows in pool.map(feature_batch, tasks, chunksize=1):
                        for row in rows:
                            writer.writerow(row)
                            if not row["input_finite"]:
                                excluded[str(row["quality_class"])] += 1
                            else:
                                counts[str(row["quality_class"])] += 1
                            for name in FEATURE_NAMES:
                                missing[name] += row[name] is None
                        finished += len(rows)
                        output.flush()
                        print(
                            f"FEATURE_PROGRESS {finished}/{sum(all_counts.values())} elapsed={time.perf_counter() - start:.1f}s",
                            flush=True,
                        )
                    base.with_suffix(".dat").unlink()
                    base.with_suffix(".hea").unlink()
    if protected != protected_hashes():
        raise ValueError("Existing Challenge model/report changed during preparation.")
    if sha256_file(archive_path) != audit["archive_sha256"]:
        raise ValueError("Source archive changed during preparation.")
    audit.update(
        missing_or_corrupted_ecg_records=[],
        ecg_crc_and_published_sha256_verified=len(records),
        accelerometer_integrity="Not decoded or CRC-checked; excluded from this ECG-only task.",
        missing_feature_counts=dict(missing),
        nonfinite_input_windows_excluded_from_supervision=dict(excluded),
        supervised_class_window_counts=dict(counts),
        feature_version=FEATURE_VERSION,
        quality_config=CONFIG.model_dump(),
        created_at=datetime.now(UTC).isoformat(),
    )
    audit["memory_strategy"] = {
        "zip_stream_chunk_bytes": 1024 * 1024,
        "max_compact_ecg_bytes_on_disk": max_compact,
        "worker_count": workers,
        "max_raw_read_samples_per_worker": 320000,
        "max_raw_float64_array_bytes_per_worker": 320000 * 8,
        "description": "Stream each ECG ZIP member once in 1 MiB chunks for CRC/SHA256, discard unselected regions immediately, retain only accepted windows for one recording, use WFDB sample-range reads of <=320 s per worker, extract SQIs independently per 10 s window, delete that compact record before advancing. ACC payloads never read. Feature rows appended incrementally.",
        "process_peak_rss_bytes": None,
        "peak_rss_note": "Total process peak RSS not measured; buffer limits exclude Python/scipy/wfdb runtime and detector work arrays.",
    }
    partial.rename(FEATURES)
    write_json_new(LABEL_AUDIT, audit)
    write_json_new(
        META,
        {
            "dataset_source": "BUT_QDB",
            "feature_version": FEATURE_VERSION,
            "quality_config": CONFIG.model_dump(),
            "feature_file_sha256": sha256_file(FEATURES),
            "label_audit_sha256": sha256_file(LABEL_AUDIT),
            "label_audit": str(LABEL_AUDIT),
            "row_count": finished,
            "protected_challenge_hashes": protected,
            "elapsed_seconds": time.perf_counter() - start,
        },
    )


def cross_domain(held):
    path = BASE / "models/challenge2011-sqi-v2-research.json"
    if not path.exists():
        return {"status": "skipped", "reason": "No existing Challenge model."}
    model = json.loads(path.read_text())
    names = model["feature_list"]
    expected = dict(model["metadata"]["quality_config"])
    actual = CONFIG.model_dump()
    differing = {key for key in actual if actual[key] != expected[key]}
    if differing - {"powerline_frequency"} or (differing and "powerline_ratio" in names):
        return {"status": "skipped", "reason": "Feature configuration mismatch affects Challenge inputs."}
    x = held[names].to_numpy(float)
    missing = ~np.isfinite(x)
    z = np.column_stack([np.where(missing, model["imputation_medians"], x), missing.astype(float)])
    z = (z - model["means"]) / model["scales"]
    p = expit(
        model["calibration_coefficient"] * (z @ model["coefficients"] + model["intercept"])
        + model["calibration_intercept"]
    )
    return {
        "status": "descriptive only",
        "model_path": str(path),
        "model_sha256": sha256_file(path),
        "scope": "Final BUT QDB test subjects only; no label mapping and no direct accuracy/AUROC.",
        "configuration_note": "Challenge has no powerline configuration; its fitted features exclude powerline_ratio, so all features it consumes are identical under the QDB config.",
        "native_qdb_class_probability_summaries": {
            str(c): {
                "count": int((held.quality_class == c).sum()),
                "mean_challenge_acceptable_probability": float(p[held.quality_class == c].mean()),
                "percentiles_5_50_95": np.quantile(p[held.quality_class == c], [0.05, 0.5, 0.95]).tolist(),
            }
            for c in (1, 2, 3)
        },
        "interpretation": "Challenge 2011 short 12-lead record acceptability labels are not equivalent to BUT QDB long-term single-lead morphology/QRS quality. These distributions describe model responses under domain shift and do not validate either model in the other domain.",
    }


def train(seed):
    for path in (MODEL, TEST_REPORT, SPLIT_AUDIT):
        if path.exists():
            raise FileExistsError(
                f"Final results already exist; refusing repeat test tuning or overwrite: {path}"
            )
    meta = json.loads(META.read_text())
    if meta["feature_file_sha256"] != sha256_file(FEATURES) or meta["label_audit_sha256"] != sha256_file(
        LABEL_AUDIT
    ):
        raise ValueError("Features or label audit changed after preparation.")
    if meta["quality_config"] != CONFIG.model_dump() or meta["feature_version"] != FEATURE_VERSION:
        raise ValueError("Feature version/configuration mismatch.")
    frame = pd.read_csv(FEATURES, dtype={"subject_id": str, "recording_id": str})
    if set(frame.dataset_source) != {"BUT_QDB"} or set(frame.feature_version) != {FEATURE_VERSION}:
        raise ValueError("Unexpected dataset or feature source.")
    # Never substitute data for WFDB missing samples. Retain excluded rows in CSV/audit.
    frame = frame[frame.input_finite & frame[FEATURE_NAMES].notna().any(axis=1)].reset_index(drop=True)
    split, split_audit = partition(frame, seed)
    write_json_new(SPLIT_AUDIT, split_audit)
    print(json.dumps(split_audit, indent=2), flush=True)
    training, validation = frame.iloc[split["train"]], frame.iloc[split["validation"]]
    state, selection = select_and_calibrate(training, validation, seed)
    print(
        f"Selection frozen: C={selection['selected_C']}, temperature={state['temperature']:.6f}; evaluating test once.",
        flush=True,
    )
    held = frame.iloc[split["test"]]
    p = probabilities(held, state)
    uncalibrated = probabilities(held, state, calibrated=False)
    test_metrics = metrics(held.quality_class, p)
    limitations = [
        "15 subjects, with only 3 held-out test subjects; adjacent windows and repeated recordings are correlated.",
        "Class 3 is heavily concentrated in one subject (see per-record audit); class weighting cannot supply missing subject diversity.",
        "Single dataset, acquisition system and environment; no external-domain validation or clinical validation.",
        "Only unambiguous 10-second annotated windows; discarded transition windows and unannotated regions may be harder in practice.",
        "Annotation fourth-stream identity is corroborated from the bundled reader's structure and sample-wise expert agreement; reader comments do not explicitly name consensus. Supplied discrepancies retained.",
        "Consensus quality is a reference target, not a guarantee of downstream QRS detector or morphology performance.",
        "50 Hz spectral feature configured; acquisition rails/resolution not assumed; observed-extrema clipping is a proxy.",
        "Temperature calibration uses three validation subjects and preserves multiclass argmax; it cannot correct all domain or class-specific bias.",
        "Probabilities are research outputs, not clinical confidence or a universal 0-100 score.",
    ]
    report = {
        "status": "training_and_evaluation_completed",
        "dataset_source": "BUT_QDB",
        "evaluation_split": "Previously untouched subject-grouped test; evaluated after selection/calibration frozen",
        "test_metrics": test_metrics,
        "split_audit": split_audit,
        "model_selection": selection,
        "calibration": {
            "temperature": state["temperature"],
            "test_before": calibration_metrics(held.quality_class, uncalibrated),
            "test_after": calibration_metrics(held.quality_class, p),
        },
        "per_test_subject": {
            s: metrics(held.loc[held.subject_id == s, "quality_class"], p[held.subject_id == s])
            for s in sorted(held.subject_id.unique())
        },
        "uncertainty": clustered_uncertainty(held, p),
        "optional_QRS_usability": qrs_usability(held.quality_class, p),
        "challenge_cross_domain": cross_domain(held),
        "feature_list": state["feature_list"],
        "limitations": limitations,
        "suitability": {
            "BUT_QDB_like_single_lead_research": "Exploratory baseline only; assess reported class errors and small-subject uncertainty.",
            "generic_uploaded_single_lead_ECG": "Not established; requires independent validation.",
            "wearable_patch_ECG": "Research candidate for similar acquisition; no validation for other devices/populations.",
            "12_lead_ECG": "Not validated; labels and lead structure differ.",
            "universal_ECG_quality_assessment": "Not supported.",
        },
        "website_model_changed": False,
        "datasets_combined": False,
        "skipped": [
            "Separate binary model fitting: optional QRS-usability derived from native probabilities instead.",
            "Reverse Challenge-label accuracy: incompatible native labels.",
            "ACC extraction/integrity: ECG-only task.",
        ],
    }
    protected = protected_hashes()
    if protected != meta["protected_challenge_hashes"]:
        raise ValueError("Challenge artifact/report hashes changed.")
    artifact = {
        "artifact_type": "butqdb_native_multiclass_research",
        "schema_version": 1,
        "feature_version": FEATURE_VERSION,
        **state,
        "metadata": {
            "name": "BUT QDB native three-class ECG SQI v2 research model",
            "dataset_source": "BUT_QDB",
            "classes": {
                "1": "P/QRS/T morphology analyzable",
                "2": "QRS detectable; detailed morphology unreliable",
                "3": "QRS not reliably detectable",
            },
            "training_date": datetime.now(UTC).isoformat(),
            "quality_config": CONFIG.model_dump(),
            "feature_file_sha256": meta["feature_file_sha256"],
            "label_audit_sha256": meta["label_audit_sha256"],
            "split_audit": split_audit,
            "model_selection": selection,
            "validation_status": "Exploratory internal subject-held-out research; external application domain unvalidated",
            "calibration_method": "validation-only scalar temperature",
            "test_metrics": test_metrics,
            "test_report_path": str(TEST_REPORT),
            "deployment_enabled": False,
            "sklearn_version": sklearn.__version__,
            "wfdb_version": wfdb.__version__,
            "python_version": platform.python_version(),
            "limitations": limitations,
        },
    }
    # Verify JSON data-only export exactly reproduces in-memory probabilities.
    encoded = json.dumps(artifact, allow_nan=False)
    recovered = json.loads(encoded)
    if not np.allclose(probabilities(held, recovered), p, rtol=0, atol=1e-14):
        raise ValueError("Exported artifact failed prediction equivalence.")
    prediction_path = TEST_REPORT.with_name("butqdb-sqi-v2-test-predictions.csv")
    predictions = held[FIELDS[:10]].copy()
    for i in range(3):
        predictions[f"class_{i + 1}_probability"] = p[:, i]
    predictions["predicted_class"] = 1 + p.argmax(axis=1)
    predictions.to_csv(prediction_path, index=False, mode="x")
    report["test_predictions_sha256"] = sha256_file(prediction_path)
    report["protected_challenge_hashes_verified"] = protected
    write_json_new(TEST_REPORT, report)
    # Model is published LAST: its presence certifies successful final evaluation.
    write_json_new(MODEL, recovered)
    print(json.dumps(test_metrics, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=BASE.parent / "training2")
    parser.add_argument("--stage", choices=["all", "features", "train"], default="all")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=min(4, os.cpu_count() or 1))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.stage in ("all", "features"):
        prepare(args.root, args.workers)
    if args.stage in ("all", "train"):
        train(args.seed)
