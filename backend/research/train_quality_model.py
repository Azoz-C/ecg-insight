"""Offline grouped model selection + held-out sigmoid calibration. Never examines final test features."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import StratifiedGroupKFold

from app.quality.features import FEATURE_NAMES
from app.quality.model import QualityModelArtifact


def partition(frame, seed=42):
    if frame.groupby("record_id")["group_id"].nunique().max() != 1:
        raise ValueError("Each original record must have exactly one split group.")
    if not set(frame.label).issubset({0, 1}) or frame.label.nunique() != 2:
        raise ValueError("Binary real quality labels 0 and 1 are required.")
    outer = StratifiedGroupKFold(5, shuffle=True, random_state=seed)
    rest, test = next(outer.split(frame, frame.label, frame.group_id))
    inner = StratifiedGroupKFold(4, shuffle=True, random_state=seed + 1)
    train, val = next(inner.split(frame.iloc[rest], frame.iloc[rest].label, frame.iloc[rest].group_id))
    splits = {"train": rest[train], "validation": rest[val], "test": test}
    groups = {k: set(frame.iloc[v].group_id.astype(str)) for k, v in splits.items()}
    if any(
        groups[a] & groups[b] for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))
    ):
        raise ValueError("Group leakage detected.")
    if any(frame.iloc[indices].label.nunique() != 2 for indices in splits.values()):
        raise ValueError("Each split requires both classes; more labeled groups are needed.")
    return splits


def transform(values, medians, means=None, scales=None):
    missing = ~np.isfinite(values)
    expanded = np.column_stack([np.where(missing, medians, values), missing.astype(float)])
    return expanded if means is None else (expanded - means) / scales


def fit_base(x, y, c):
    # Missingness is explicit. All-missing training columns are removed before calling this function.
    medians = np.nanmedian(x, axis=0)
    if not np.all(np.isfinite(medians)):
        raise ValueError("A training fold has an all-missing feature; use a supported common feature subset.")
    expanded = transform(x, medians)
    means = expanded.mean(axis=0)
    scales = expanded.std(axis=0)
    scales = np.where(scales == 0, 1, scales)
    model = LogisticRegression(C=c, max_iter=3000).fit((expanded - means) / scales, y)
    return model, medians, means, scales


def train(features_path, output, seed=42):
    frame = pd.read_csv(features_path, dtype={"group_id": str, "record_id": str})
    metadata = json.loads(features_path.with_suffix(".metadata.json").read_text())
    if metadata.get("feature_version") != "ecg-sqi-v2.0":
        raise ValueError("Feature version mismatch.")
    split = partition(frame, seed)
    training = frame.iloc[split["train"]]
    validation = frame.iloc[split["validation"]]
    names = [k for k in FEATURE_NAMES if k in training and training[k].notna().any()]
    x = training[names].to_numpy(float)
    y = training.label.to_numpy(int)
    cv = StratifiedGroupKFold(3, shuffle=True, random_state=seed + 2)
    folds = list(cv.split(x, y, training.group_id))
    # Only training groups determine feature eligibility and hyperparameters.
    names = [k for k in names if all(training.iloc[a][k].notna().any() for a, _ in folds)]
    if not names:
        raise ValueError("No eligible training features.")
    x = training[names].to_numpy(float)
    trials = []
    for c in (0.01, 0.1, 1.0, 10.0):
        losses = []
        for a, b in folds:
            model, medians, means, scales = fit_base(x[a], y[a], c)
            losses.append(
                log_loss(
                    y[b], model.predict_proba(transform(x[b], medians, means, scales))[:, 1], labels=[0, 1]
                )
            )
        trials.append({"C": c, "training_group_cv_log_loss": float(np.mean(losses))})
    selected = min(trials, key=lambda t: t["training_group_cv_log_loss"])["C"]
    model, medians, means, scales = fit_base(x, y, selected)
    validation_logits = model.decision_function(
        transform(validation[names].to_numpy(float), medians, means, scales)
    )
    # Unregularized sigmoid calibration fitted ONLY on independent validation groups.
    calibrator = LogisticRegression(C=np.inf, max_iter=3000).fit(validation_logits[:, None], validation.label)
    partitions = {
        name: {
            "rows": len(indices),
            "groups": sorted(frame.iloc[indices].group_id.unique().tolist()),
            "class_distribution": frame.iloc[indices].label.value_counts().sort_index().to_dict(),
        }
        for name, indices in split.items()
    }
    meta = {
        "name": "ECG technical-acceptability logistic model",
        "version": "research-1",
        "training_dataset": metadata["dataset"],
        "dataset_source": metadata.get("dataset_source"),
        "label_files": metadata.get("label_files"),
        "label_audit": metadata.get("label_audit"),
        "training_date": datetime.now(UTC).isoformat(),
        "calibration_method": "sigmoid",
        "validation_status": "research; application domain not validated",
        "sklearn_version": sklearn.__version__,
        "feature_list": names,
        "quality_config": metadata["quality_config"],
        "deployment_domain": "challenge2011_record_label_proxy",
        "application_validation_report": None,
        "label_scope": metadata["label_scope"],
        "seed": seed,
        "partitions": partitions,
        "training_cv": trials,
        "decision_threshold": 0.5,
        "threshold_policy": "Equal-cost binary probability decision; not an Excellent/Good boundary.",
        "validation_metrics": {
            "calibration_fit_log_loss": float(
                log_loss(validation.label, calibrator.predict_proba(validation_logits[:, None])[:, 1])
            )
        },
        "test_metrics": None,
        "feature_file_sha256": hashlib.sha256(features_path.read_bytes()).hexdigest(),
    }
    artifact = QualityModelArtifact(
        feature_list=names,
        imputation_medians=medians.tolist(),
        means=means.tolist(),
        scales=scales.tolist(),
        coefficients=model.coef_[0].tolist(),
        intercept=float(model.intercept_[0]),
        calibration_coefficient=float(calibrator.coef_[0, 0]),
        calibration_intercept=float(calibrator.intercept_[0]),
        metadata=meta,
    )
    # Refuse accidental replacement; final evaluation must not be repeatedly tuned against one test set.
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as f:
        f.write(artifact.model_dump_json(indent=2))
    print(
        "Research artifact trained and calibrated. Test data untouched. Runtime deployment remains disabled for arbitrary single-lead ECGs."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    train(args.features, args.output, args.seed)
