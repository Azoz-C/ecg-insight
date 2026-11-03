"""Post-hoc BUT-QDB cascade; never imported by application runtime.

Run from backend: python -m research.priority5.stage_b_exploratory
Outputs are created exclusively under docs/priority5 and refuse overwrite.
"""

import hashlib
import json
import platform
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from threadpoolctl import threadpool_limits

from research.stage7a_model import DEVELOPMENT, TEST, VALIDATION, subject_class_weights

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "backend/research/models/butqdb-sqi-v2-research.features.csv"
STAGE_A = ROOT / "backend/research/results/step7a-qrs-usability-results.json"
OUT = ROOT / "docs/priority5/stage-b-exploratory-results.json"
FEATURES = ["spectral_sqi", "detector_agreement_sqi", "template_correlation_mean", "baseline_wander_ratio"]
LOWER = np.array([0, 0, -1, 0])
EXPECTED_CACHE = "512f248640827c2a85b7fc915a6db0557c682b6bbad53eb44ea76d243017b581"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def values(frame):
    a = frame[FEATURES].to_numpy(float)
    valid = np.isfinite(a)
    invalid = np.isinf(a).any(axis=1) | (valid & ((a < LOWER) | (a > 1))).any(axis=1) | ~valid.any(axis=1)
    patterns = np.array(["".join(map(str, row.astype(int))) for row in np.isnan(a)])
    return a, invalid, patterns


def expanded(a, medians):
    missing = np.isnan(a)
    return np.column_stack((np.where(missing, medians, a), missing.astype(float)))


def fit(frame, excluded):
    if not set(frame.subject_id) <= set(DEVELOPMENT) or set(frame.subject_id) & set(excluded):
        raise ValueError("Stage B fit contains a nondevelopment or excluded subject")
    if not frame.quality_class.isin([1, 2]).all():
        raise ValueError("Stage B fit must use only reference C1/C2 windows")
    a, invalid, patterns = values(frame)
    if invalid.any() or np.isnan(a).all(axis=0).any():
        raise ValueError("Unsupported training evidence")
    medians = np.nanmedian(a, axis=0)
    y = (frame.quality_class.to_numpy() == 2).astype(int)
    weights, weight_summary = subject_class_weights(frame.subject_id, y)
    model = LogisticRegression(
        C=1, solver="lbfgs", l1_ratio=0, tol=1e-8, max_iter=1000, random_state=20260914
    )
    with threadpool_limits(limits=1):
        model.fit(expanded(a, medians), y, sample_weight=weights)
    return {
        "subjects": sorted(frame.subject_id.unique()),
        "excluded": list(excluded),
        "medians": medians.tolist(),
        "patterns": sorted(set(patterns)),
        "coefficients": model.coef_[0].tolist(),
        "intercept": float(model.intercept_[0]),
        "weighting": weight_summary,
        "iterations": model.n_iter_.tolist(),
    }


def score(state, frame):
    a, invalid, patterns = values(frame)
    supported = ~invalid & np.isin(patterns, state["patterns"])
    probability = np.full(len(a), np.nan)
    probability[supported] = expit(
        expanded(a[supported], np.array(state["medians"])) @ np.array(state["coefficients"])
        + state["intercept"]
    )
    return probability


def cascade_metrics(y, pred):
    assessed = pred != 0
    matrix = [[int(((y == t) & (pred == p)).sum()) for p in [1, 2, 3, 0]] for t in [1, 2, 3]]
    if not assessed.any():
        return {"matrix_rows_1_2_3_columns_1_2_3_abstain": matrix, "coverage": 0}
    precision, recall, f1, support = precision_recall_fscore_support(
        y[assessed], pred[assessed], labels=[1, 2, 3], zero_division=0
    )
    return {
        "matrix_rows_1_2_3_columns_1_2_3_abstain": matrix,
        "coverage": float(assessed.mean()),
        "precision": precision.tolist(),
        "recall": recall.tolist(),
        "f1": f1.tolist(),
        "support_scored": support.tolist(),
        "macro_f1": float(
            f1_score(y[assessed], pred[assessed], labels=[1, 2, 3], average="macro", zero_division=0)
        ),
        "balanced_accuracy": float(balanced_accuracy_score(y[assessed], pred[assessed])),
        "false_usable_c3": int(((y == 3) & np.isin(pred, [1, 2])).sum()),
        "false_unusable_c1_c2": int((np.isin(y, [1, 2]) & (pred == 3)).sum()),
        "c3_abstentions": int(((y == 3) & (pred == 0)).sum()),
    }


def interval(frame, y, pred):
    # Subject-cluster percentile bootstrap; estimates with <2 classes are omitted.
    groups = np.array(sorted(frame.subject_id.unique()))
    rng = np.random.default_rng(20260914)
    scores = []
    ids = frame.subject_id.to_numpy()
    for _ in range(1000):
        idx = np.concatenate(
            [np.flatnonzero(ids == g) for g in rng.choice(groups, len(groups), replace=True)]
        )
        valid = pred[idx] != 0
        if valid.any() and len(np.unique(y[idx][valid])) == 3:
            scores.append(
                f1_score(y[idx][valid], pred[idx][valid], labels=[1, 2, 3], average="macro", zero_division=0)
            )
    return {
        "method": "subject-cluster percentile bootstrap, 1000 replicates; only replicates containing all classes",
        "valid_replicates": len(scores),
        "macro_f1_95_percent_interval": np.percentile(scores, [2.5, 97.5]).tolist() if scores else None,
        "caution": "exploratory and unstable with few independent subjects; resamples missing a class omitted",
    }


def evaluate(frame, probabilities):
    y = frame.quality_class.to_numpy()
    a = frame.p_qrs_unreliable.to_numpy(float)
    a_available = np.isfinite(a)
    b_available = np.isfinite(probabilities)
    prediction = np.zeros(len(y), dtype=int)
    prediction[a_available & (a >= 0.5)] = 3
    routed = a_available & (a < 0.5) & b_available
    prediction[routed] = np.where(probabilities[routed] >= 0.5, 2, 1)
    baseline = np.zeros(len(y), dtype=int)
    baseline[a_available & (a >= 0.5)] = 3
    baseline[a_available & (a < 0.5)] = 1
    conditional = np.isin(y, [1, 2]) & b_available
    cy = (y[conditional] == 2).astype(int)
    cp = probabilities[conditional]
    bins = []
    for low in np.arange(0, 1, 0.1):
        mask = (cp >= low) & (cp < low + 0.1 if low < 0.9 else cp <= 1)
        bins.append(
            {
                "lower": float(low),
                "count": int(mask.sum()),
                "mean_probability": float(cp[mask].mean()) if mask.any() else None,
                "observed_c2_fraction": float(cy[mask].mean()) if mask.any() else None,
            }
        )
    return {
        "subjects": sorted(frame.subject_id.unique()),
        "windows": len(y),
        "cascade": cascade_metrics(y, prediction),
        "always_c1_comparator_cascade": cascade_metrics(y, baseline),
        "cascade_interval": interval(frame, y, prediction),
        "conditional_stage_b": {
            "coverage_of_reference_c1_c2": float(conditional.sum() / np.isin(y, [1, 2]).sum()),
            "confusion_true_c1_c2_pred_c1_c2": confusion_matrix(cy, cp >= 0.5, labels=[0, 1]).tolist(),
            "brier_uncalibrated": float(brier_score_loss(cy, cp)),
            "calibration_bins": bins,
        },
    }


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    if digest(CACHE) != EXPECTED_CACHE:
        raise ValueError("Unexpected immutable cache digest")
    src = json.loads(STAGE_A.read_text(encoding="utf-8"))
    cache = pd.read_csv(CACHE, dtype={"subject_id": str, "recording_id": str})
    saved = pd.DataFrame(src["window_rows"], columns=src["window_columns"])
    if len(cache) != len(saved) or saved.cache_row.tolist() != list(range(len(cache))):
        raise ValueError("Unexpected cache row linkage")
    for key in ["subject_id", "recording_id", "start_sample", "end_sample", "quality_class"]:
        if not np.array_equal(cache[key].astype(str), saved[key].astype(str)):
            raise ValueError(f"Identity mismatch: {key}")
    if not saved.stage0_status.eq("available").all() or not cache.input_finite.all():
        raise ValueError("Unexpected Stage 0 or input status")
    cache["p_qrs_unreliable"] = pd.to_numeric(saved.p_qrs_unreliable)
    all_probs = np.full(len(cache), np.nan)
    states = {}
    for subject in DEVELOPMENT:
        train = cache[
            cache.subject_id.isin(DEVELOPMENT)
            & cache.subject_id.ne(subject)
            & cache.quality_class.isin([1, 2])
        ]
        states[subject] = fit(train, [subject])
        select = cache.subject_id.eq(subject).to_numpy()
        all_probs[select] = score(states[subject], cache.loc[select])
    states["final"] = fit(
        cache[cache.subject_id.isin(DEVELOPMENT) & cache.quality_class.isin([1, 2])], VALIDATION + TEST
    )
    for subject_set in (VALIDATION, TEST):
        select = cache.subject_id.isin(subject_set).to_numpy()
        all_probs[select] = score(states["final"], cache.loc[select])
    result = {
        "qualification": "research-only, post-hoc; not production inference",
        "input_sha256": digest(CACHE),
        "stage_a_results_sha256": digest(STAGE_A),
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "sklearn": sklearn.__version__,
        },
        "features": FEATURES,
        "seed": 20260914,
        "threshold": 0.5,
        "calibration": "none",
        "models": states,
        "populations": {},
    }
    for name, subjects in [
        ("development_oof", DEVELOPMENT),
        ("validation_exposed", VALIDATION),
        ("test_exposed", TEST),
    ]:
        select = cache.subject_id.isin(subjects).to_numpy()
        result["populations"][name] = evaluate(cache.loc[select], all_probs[select])
    with OUT.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
