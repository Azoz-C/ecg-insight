"""Final held-out evaluation. Output cannot overwrite a previous evaluation report."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    roc_auc_score,
)

from app.quality.common import feature
from app.quality.inference import probability
from app.quality.model import QualityModelArtifact


def metrics(y, p):
    predicted = np.asarray(p) >= 0.5
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    observed, forecast = calibration_curve(y, p, n_bins=10, strategy="quantile")
    return {
        "sample_count": len(y),
        "class_distribution": {
            "unacceptable": int(np.sum(np.asarray(y) == 0)),
            "acceptable": int(np.sum(np.asarray(y) == 1)),
        },
        "AUROC": float(roc_auc_score(y, p)),
        "AUPRC": float(average_precision_score(y, p)),
        "sensitivity": float(tp / (tp + fn)),
        "specificity": float(tn / (tn + fp)),
        "balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "Brier_score": float(brier_score_loss(y, p)),
        "calibration_curve": {"mean_predicted": forecast.tolist(), "observed_fraction": observed.tolist()},
        "positive_class": "acceptable",
        "decision_threshold": 0.5,
    }


def evaluate(features, model_path, output):
    model = QualityModelArtifact.model_validate_json(model_path.read_text())
    if hashlib.sha256(features.read_bytes()).hexdigest() != model.metadata["feature_file_sha256"]:
        raise ValueError("Dataset changed after partitioning/training.")
    frame = pd.read_csv(features, dtype={"group_id": str, "record_id": str})
    parts = model.metadata["partitions"]
    test = set(parts["test"]["groups"])
    if test & (set(parts["train"]["groups"]) | set(parts["validation"]["groups"])):
        raise ValueError("Group leakage.")
    held = frame[frame.group_id.isin(test)]
    p = []
    for _, row in held.iterrows():
        result = probability(model, {k: feature(row[k], "offline feature") for k in model.feature_list})
        if result is None:
            raise ValueError(
                "Test example has no available model features; define and report a missing-input policy before evaluation."
            )
        p.append(result)
    report = {
        "evaluation_split": "untouched final test groups",
        "metrics": metrics(held.label.to_numpy(), p),
        "partitions": parts,
        "model_metadata": model.metadata,
        "limitation": "Lead examples share record labels and are correlated; these are proxy-label metrics, not clinical or wearable single-lead validation.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report["metrics"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.features, args.model, args.output)
