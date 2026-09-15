"""Recording-level, noisy-positive logistic baseline; offline research only."""

import warnings

import numpy as np
from scipy.special import expit
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold, train_test_split

from research.challenge2017_data import RECORD_FEATURES, label_counts

SEED = 42
C_GRID = (0.01, 0.1, 1.0, 10.0)
MIN_VALIDATION_SPECIFICITY = 0.95


def partition(frame, seed=SEED):
    if frame.recording_id.duplicated().any():
        raise ValueError("Expected exactly one labeled example per recording.")
    grouped = frame.groupby("waveform_sha256", sort=False)
    if (grouped.original_label.nunique() > 1).any():
        raise ValueError("Identical waveforms have conflicting reference labels; resolve before training.")
    if not np.array_equal(
        frame.noisy_target.to_numpy(), (frame.original_label == "~").astype(int).to_numpy()
    ):
        raise ValueError("Target does not match authoritative original labels.")
    groups = frame.drop_duplicates("waveform_sha256").reset_index(drop=True)
    indices = np.arange(len(groups))
    rest, test = train_test_split(indices, test_size=0.15, random_state=seed, stratify=groups.original_label)
    train, val = train_test_split(
        rest, test_size=0.15 / 0.85, random_state=seed + 1, stratify=groups.iloc[rest].original_label
    )
    splits = {
        name: np.flatnonzero(frame.waveform_sha256.isin(groups.iloc[ix].waveform_sha256))
        for name, ix in (("train", train), ("validation", val), ("test", test))
    }
    ids = {name: set(frame.iloc[ix].recording_id) for name, ix in splits.items()}
    overlaps = {
        f"{a}_intersection_{b}": sorted(ids[a] & ids[b])
        for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))
    }
    if any(overlaps.values()) or set.union(*ids.values()) != set(frame.recording_id):
        raise ValueError("Recording overlap or incomplete partition.")
    if any(set(frame.iloc[ix].noisy_target) != {0, 1} for ix in splits.values()):
        raise ValueError("Every split must contain noisy and not-noisy recordings.")
    return splits, {
        "seed": seed,
        "zero_recording_leakage": True,
        "recording_overlaps": overlaps,
        "exact_duplicate_waveform_groups": [g.recording_id.tolist() for _, g in grouped if len(g) > 1],
        "waveform_group_count": len(groups),
        "zero_waveform_group_leakage": True,
        "policy": "Seeded approximately 70/15/15 split of waveform-hash groups, stratified by original N/A/O/~ labels; each duplicate pair stays together. All original recording IDs are retained and all windows are aggregated before splitting.",
        "subject_separation": "No reliable patient identity is available; patient-level independence cannot be established.",
        "partitions": {
            name: {
                "recordings": sorted(ids[name]),
                "recording_count": len(ix),
                "waveform_groups": int(frame.iloc[ix].waveform_sha256.nunique()),
                "original_label_counts": label_counts(frame.iloc[ix].original_label),
                "noisy": int(frame.iloc[ix].noisy_target.sum()),
                "not_noisy": int((frame.iloc[ix].noisy_target == 0).sum()),
            }
            for name, ix in splits.items()
        },
    }


def transform(frame, state):
    x = frame[state["feature_list"]].to_numpy(float)
    missing = ~np.isfinite(x)
    expanded = np.column_stack([np.where(missing, state["imputation_medians"], x), missing.astype(float)])
    return (expanded - state["means"]) / state["scales"]


def fit_base(frame, c):
    names = []
    for name in RECORD_FEATURES:
        x = frame[name].to_numpy(float)
        finite = x[np.isfinite(x)]
        # Constant observed values may still have useful variable missingness.
        if len(finite) and (np.ptp(finite) > 0 or len(finite) < len(x)):
            names.append(name)
    if not names or set(frame.noisy_target) != {0, 1}:
        raise ValueError("Training requires both targets and informative available features.")
    values = frame[names].to_numpy(float)
    missing = ~np.isfinite(values)
    medians = np.nanmedian(np.where(missing, np.nan, values), axis=0)
    expanded = np.column_stack([np.where(missing, medians, values), missing.astype(float)])
    means, scales = expanded.mean(axis=0), expanded.std(axis=0)
    scales[scales == 0] = 1
    state = {
        "feature_list": names,
        "imputation_medians": medians.tolist(),
        "means": means.tolist(),
        "scales": scales.tolist(),
        "classes": [0, 1],
    }
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model = LogisticRegression(C=c, solver="lbfgs", class_weight="balanced", max_iter=5000)
        model.fit(transform(frame, state), frame.noisy_target)
    if model.classes_.tolist() != [0, 1]:
        raise ValueError("Unexpected class ordering.")
    state.update(coefficients=model.coef_[0].tolist(), intercept=float(model.intercept_[0]))
    return state


def logits(frame, state):
    return transform(frame, state) @ np.asarray(state["coefficients"]) + state["intercept"]


def probability(frame, state, calibrated=True):
    score = logits(frame, state)
    if calibrated:
        score = state["calibration_coefficient"] * score + state["calibration_intercept"]
    p = expit(score)
    if not np.isfinite(p).all():
        raise ValueError("Invalid probabilities.")
    return p


def fit_and_select(training, validation, seed=SEED):
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=seed + 2)
    folds = list(cv.split(training, training.noisy_target, groups=training.waveform_sha256))
    for a, b in folds:
        if set(training.iloc[a].waveform_sha256) & set(training.iloc[b].waveform_sha256):
            raise ValueError("Identical waveforms overlap across training CV partitions.")
    trials = []
    for c in C_GRID:
        scores = []
        for a, b in folds:
            state = fit_base(training.iloc[a], c)
            scores.append(
                float(
                    average_precision_score(
                        training.iloc[b].noisy_target, probability(training.iloc[b], state, calibrated=False)
                    )
                )
            )
        trials.append({"C": c, "fold_noisy_AUPRC": scores, "mean_noisy_AUPRC": float(np.mean(scores))})
    selected = max(trials, key=lambda row: row["mean_noisy_AUPRC"])["C"]
    state = fit_base(training, selected)
    val_logits = logits(validation, state)
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        calibrator = LogisticRegression(C=np.inf, solver="lbfgs", max_iter=3000)
        calibrator.fit(val_logits[:, None], validation.noisy_target)
    state["calibration_coefficient"] = float(calibrator.coef_[0, 0])
    state["calibration_intercept"] = float(calibrator.intercept_[0])
    val_p = probability(validation, state)
    threshold, curve = select_threshold(validation.noisy_target.to_numpy(), val_p)
    state["decision_threshold"] = threshold
    details = {
        "classifier": "L2 logistic regression; lbfgs; noisy is positive",
        "selected_C": selected,
        "class_weight": "balanced, fit separately from each training fold only",
        "training_class_weights": {
            str(c): len(training) / (2 * int((training.noisy_target == c).sum())) for c in (0, 1)
        },
        "hyperparameter_selection": "Highest mean noisy-class average precision over five stratified training-only CV folds grouped by waveform hash",
        "cv_trials": trials,
        "cv_folds": [
            {
                "train_recordings": training.iloc[a].recording_id.tolist(),
                "held_recordings": training.iloc[b].recording_id.tolist(),
                "train_noisy": int(training.iloc[a].noisy_target.sum()),
                "held_noisy": int(training.iloc[b].noisy_target.sum()),
            }
            for a, b in folds
        ],
        "preprocessing": "Each fit removes all-missing and invariant training columns, preserving variable missingness; fits median imputation, explicit missingness indicators and population standardization only on its training rows.",
        "dropped_training_features": [name for name in RECORD_FEATURES if name not in state["feature_list"]],
        "calibration": "Unweighted unregularized sigmoid/Platt scaling fitted only on validation-record logits and labels",
        "threshold_policy": "Maximize validation noisy recall subject to specificity >=0.95; ties favor higher specificity, then higher threshold. This rule was fixed before fitting.",
        "threshold": threshold,
        "validation_threshold_curve": curve,
        "validation_default": classification_metrics(validation.noisy_target, val_p, 0.5),
        "validation_selected": classification_metrics(validation.noisy_target, val_p, threshold),
        "validation_calibration_before": calibration_metrics(validation.noisy_target, expit(val_logits)),
        "validation_calibration_after": calibration_metrics(validation.noisy_target, val_p),
        "validation_caution": "Calibration and threshold selection reuse the same validation recordings; their reported fit/selection metrics are optimistic. Test remains independent.",
    }
    return state, details


def select_threshold(y, p, minimum_specificity=MIN_VALIDATION_SPECIFICITY):
    fpr, recall, thresholds = roc_curve(y, p, pos_label=1, drop_intermediate=False)
    curve = [
        {"threshold": float(t), "recall": float(r), "specificity": float(1 - f)}
        for f, r, t in zip(fpr, recall, thresholds, strict=True)
        if np.isfinite(t) and 0 <= t <= 1
    ]
    # p=1 is a valid boundary and can classify every record negative when max(p)<1.
    curve.append(
        {
            "threshold": 1.0,
            "recall": float(np.mean(p[np.asarray(y) == 1] >= 1)),
            "specificity": float(np.mean(p[np.asarray(y) == 0] < 1)),
        }
    )
    feasible = [row for row in curve if row["specificity"] >= minimum_specificity]
    if not feasible:
        raise ValueError("No valid probability threshold satisfies the declared specificity constraint.")
    best = max(feasible, key=lambda row: (row["recall"], row["specificity"], row["threshold"]))
    return best["threshold"], curve


def wilson(successes, count):
    if not count:
        return None
    z = 1.959963984540054
    p = successes / count
    denom = 1 + z * z / count
    center = (p + z * z / (2 * count)) / denom
    half = z * np.sqrt(p * (1 - p) / count + z * z / (4 * count * count)) / denom
    return [float(max(0, center - half)), float(min(1, center + half))]


def classification_metrics(y, p, threshold):
    y = np.asarray(y, dtype=int)
    predicted = np.asarray(p) >= threshold
    tp = int(np.sum((y == 1) & predicted))
    fn = int(np.sum((y == 1) & ~predicted))
    tn = int(np.sum((y == 0) & ~predicted))
    fp = int(np.sum((y == 0) & predicted))
    recall, specificity = tp / (tp + fn), tn / (tn + fp)
    precision = tp / (tp + fp) if tp + fp else 0.0
    return {
        "threshold": float(threshold),
        "recordings": len(y),
        "noisy": tp + fn,
        "not_noisy": tn + fp,
        "class_order": ["not noisy", "noisy"],
        "confusion_matrix_rows_true_columns_predicted": [[tn, fp], [fn, tp]],
        "noisy_recall_sensitivity": recall,
        "specificity": specificity,
        "noisy_precision": precision,
        "noisy_F1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "balanced_accuracy": (recall + specificity) / 2,
        "false_negatives_noisy_missed": fn,
        "false_positives_not_noisy_flagged": fp,
        "recall_Wilson_95_percent_interval": wilson(tp, tp + fn),
        "specificity_Wilson_95_percent_interval": wilson(tn, tn + fp),
        "precision_Wilson_95_percent_interval": wilson(tp, tp + fp),
    }


def calibration_metrics(y, p):
    y, p = np.asarray(y, dtype=int), np.asarray(p, dtype=float)
    bins, ece = [], 0.0
    for i in range(10):
        mask = (p >= i / 10) & ((p < (i + 1) / 10) if i < 9 else (p <= 1))
        if mask.any():
            observed, forecast = float(y[mask].mean()), float(p[mask].mean())
            ece += mask.mean() * abs(observed - forecast)
            bins.append(
                {
                    "lower": i / 10,
                    "upper": (i + 1) / 10,
                    "count": int(mask.sum()),
                    "observed_noisy_fraction": observed,
                    "mean_noisy_probability": forecast,
                }
            )
    return {
        "Brier_score": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "ECE_10_equal_width_probability_bins": float(ece),
        "reliability_bins": bins,
        "noisy_AUPRC_average_precision": float(average_precision_score(y, p)),
        "AUROC": float(roc_auc_score(y, p)),
        "noisy_prevalence": float(y.mean()),
    }
