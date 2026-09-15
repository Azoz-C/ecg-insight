"""Research-only native 3-class logistic model; no connection to website inference."""

import warnings

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold

from app.quality.features import FEATURE_NAMES

CLASSES = [1, 2, 3]


def class_counts(labels):
    return {str(c): int(np.sum(np.asarray(labels) == c)) for c in CLASSES}


def partition(frame, seed=42):
    if not set(frame.quality_class) <= set(CLASSES):
        raise ValueError("Only official annotated classes 1, 2, 3 are allowed.")
    if any(frame.recording_id.str[:3] != frame.subject_id):
        raise ValueError("Subject IDs must be the first three recording-ID digits.")
    if frame.groupby("recording_id").subject_id.nunique().max() != 1:
        raise ValueError("One recording cannot have multiple subjects.")
    # The first feasible deterministic split is selected using class presence only.
    # No feature values or model results participate in this choice.
    splitter = GroupShuffleSplit(n_splits=100, test_size=3, random_state=seed)
    for attempt, (rest, test) in enumerate(splitter.split(frame, groups=frame.subject_id)):
        inner = GroupShuffleSplit(n_splits=1, test_size=3, random_state=seed + 1)
        train, val = next(inner.split(frame.iloc[rest], groups=frame.iloc[rest].subject_id))
        splits = {"train": rest[train], "validation": rest[val], "test": test}
        if all(set(frame.iloc[ix].quality_class) == set(CLASSES) for ix in splits.values()):
            break
    else:
        raise ValueError("No subject-only split with all classes in every split; more subjects needed.")
    groups = {name: set(frame.iloc[ix].subject_id) for name, ix in splits.items()}
    overlaps = {
        f"{a}_intersection_{b}": sorted(groups[a] & groups[b])
        for a, b in (("train", "validation"), ("train", "test"), ("validation", "test"))
    }
    if any(overlaps.values()):
        raise ValueError("Subject leakage.")
    return splits, {
        "seed": seed,
        "selection_attempt_zero_based": attempt,
        "policy": "First seeded GroupShuffleSplit with exactly 3 test and 3 validation subjects and all three classes in every split. Uses label presence only; no model outcomes.",
        "zero_subject_leakage": True,
        "subject_overlaps": overlaps,
        "overall_class_distribution": class_counts(frame.quality_class),
        "partitions": {
            name: {
                "subjects": sorted(groups[name]),
                "subject_count": len(groups[name]),
                "recordings": sorted(frame.iloc[ix].recording_id.unique()),
                "window_count": len(ix),
                "class_distribution": class_counts(frame.iloc[ix].quality_class),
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
    # Feature eligibility, imputation and scaling are independently fitted for
    # every training fold, including handling of entirely unavailable features.
    names = [name for name in FEATURE_NAMES if np.isfinite(frame[name].to_numpy(float)).any()]
    if not names or set(frame.quality_class) != set(CLASSES):
        raise ValueError("Training requires available features and all three native classes.")
    x = frame[names].to_numpy(float)
    missing = ~np.isfinite(x)
    medians = np.nanmedian(np.where(missing, np.nan, x), axis=0)
    expanded = np.column_stack([np.where(missing, medians, x), missing.astype(float)])
    means, scales = expanded.mean(axis=0), expanded.std(axis=0)
    scales[scales == 0] = 1
    state = {
        "feature_list": names,
        "imputation_medians": medians.tolist(),
        "means": means.tolist(),
        "scales": scales.tolist(),
    }
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        # lbfgs optimizes the multinomial loss for >2 classes in installed sklearn.
        model = LogisticRegression(C=c, solver="lbfgs", class_weight="balanced", max_iter=5000)
        model.fit(transform(frame, state), frame.quality_class)
    if model.classes_.tolist() != CLASSES:
        raise ValueError("Unexpected classifier class order.")
    state.update(coefficients=model.coef_.tolist(), intercepts=model.intercept_.tolist(), classes=CLASSES)
    return state


def logits(frame, state):
    coef, intercept = np.asarray(state["coefficients"]), np.asarray(state["intercepts"])
    n = len(state["feature_list"])
    if coef.shape != (3, 2 * n) or intercept.shape != (3,) or state["classes"] != CLASSES:
        raise ValueError("Invalid native multiclass artifact dimensions.")
    return transform(frame, state) @ coef.T + intercept


def probabilities(frame, state, calibrated=True):
    temperature = state["temperature"] if calibrated else 1.0
    if not np.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid calibration temperature.")
    result = softmax(logits(frame, state) / temperature, axis=1)
    if not np.isfinite(result).all() or not np.allclose(result.sum(axis=1), 1):
        raise ValueError("Invalid probabilities.")
    return result


def select_and_calibrate(training, validation, seed=42):
    splitter = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=seed + 2)
    folds = list(splitter.split(training, training.quality_class, training.subject_id))
    for a, b in folds:
        if set(training.iloc[a].subject_id) & set(training.iloc[b].subject_id):
            raise ValueError("CV subject leakage.")
        if set(training.iloc[a].quality_class) != set(CLASSES):
            raise ValueError("Grouped CV training fold lacks a class.")
    trials = []
    for c in (0.01, 0.1, 1.0, 10.0):
        scores, losses = [], []
        for a, b in folds:
            state = fit_base(training.iloc[a], c)
            p = softmax(logits(training.iloc[b], state), axis=1)
            scores.append(
                float(
                    f1_score(
                        training.iloc[b].quality_class,
                        1 + p.argmax(axis=1),
                        labels=CLASSES,
                        average="macro",
                        zero_division=0,
                    )
                )
            )
            losses.append(float(log_loss(training.iloc[b].quality_class, p, labels=CLASSES)))
        trials.append(
            {
                "C": c,
                "fold_macro_F1": scores,
                "mean_macro_F1": float(np.mean(scores)),
                "fold_log_loss": losses,
            }
        )
    selected = max(trials, key=lambda row: row["mean_macro_F1"])["C"]
    state = fit_base(training, selected)
    val_logits = logits(validation, state)
    y = validation.quality_class.to_numpy(int)
    result = minimize_scalar(
        lambda log_t: log_loss(y, softmax(val_logits / np.exp(log_t), axis=1), labels=CLASSES),
        bounds=(-5, 5),
        method="bounded",
        options={"xatol": 1e-8},
    )
    if not result.success:
        raise ValueError("Validation-only temperature calibration failed.")
    state["temperature"] = float(np.exp(result.x))
    return state, {
        "classifier": "Multinomial logistic regression, lbfgs, L2 regularization",
        "class_weight": "balanced, calculated only from each fit's training labels",
        "final_training_class_weights": {
            str(c): len(training) / (3 * int((training.quality_class == c).sum())) for c in CLASSES
        },
        "oversampling": False,
        "selected_C": selected,
        "trials": trials,
        "selection_metric": "Mean window-level macro F1 across three subject-grouped training CV folds",
        "cv_folds": [
            {
                "train_subjects": sorted(training.iloc[a].subject_id.unique()),
                "held_subjects": sorted(training.iloc[b].subject_id.unique()),
            }
            for a, b in folds
        ],
        "preprocessing": "Each fit selects non-all-missing training features, adds explicit missing indicators for every retained feature, imputes training medians, and fits training means/population scales. Constant scales become 1. No validation/test fitting.",
        "excluded_all_missing_training_features": [
            n for n in FEATURE_NAMES if n not in state["feature_list"]
        ],
        "calibration_method": "Single positive temperature minimizing validation-only multiclass log loss",
        "calibration_log_temperature_bounds": [-5, 5],
        "validation_calibration_fit_metrics": {
            "before": calibration_metrics(y, softmax(val_logits, axis=1)),
            "after": calibration_metrics(y, softmax(val_logits / state["temperature"], axis=1)),
            "caution": "These validation metrics reuse calibration fitting subjects and are optimistic; test calibration is independent.",
        },
    }


def calibration_metrics(y, p):
    y = np.asarray(y)
    one_hot = (y[:, None] == np.asarray(CLASSES)).astype(float)
    confidence = p.max(axis=1)
    correct = (1 + p.argmax(axis=1)) == y
    bins, ece = [], 0.0
    for i in range(10):
        mask = (confidence >= i / 10) & ((confidence < (i + 1) / 10) if i < 9 else (confidence <= 1))
        if mask.any():
            accuracy, mean_p = float(correct[mask].mean()), float(confidence[mask].mean())
            ece += mask.mean() * abs(accuracy - mean_p)
            bins.append(
                {
                    "lower": i / 10,
                    "upper": (i + 1) / 10,
                    "count": int(mask.sum()),
                    "accuracy": accuracy,
                    "mean_max_probability": mean_p,
                }
            )
    return {
        "log_loss": float(log_loss(y, p, labels=CLASSES)),
        "multiclass_Brier_sum": float(np.mean(np.sum((p - one_hot) ** 2, axis=1))),
        "top_label_ECE_10_equal_width_bins": float(ece),
        "reliability_bins": bins,
        "per_class_Brier": {
            str(c): float(np.mean((p[:, i] - one_hot[:, i]) ** 2)) for i, c in enumerate(CLASSES)
        },
    }


def metrics(y, p):
    y = np.asarray(y)
    predicted = 1 + p.argmax(axis=1)
    cm = confusion_matrix(y, predicted, labels=CLASSES)
    precision, recall, f1, support = precision_recall_fscore_support(
        y, predicted, labels=CLASSES, zero_division=0
    )
    per_class = {}
    for i, c in enumerate(CLASSES):
        tp, fn, fp = int(cm[i, i]), int(cm[i].sum() - cm[i, i]), int(cm[:, i].sum() - cm[i, i])
        tn = len(y) - tp - fn - fp
        valid = 0 < int((y == c).sum()) < len(y)
        per_class[str(c)] = {
            "precision": float(precision[i]),
            "recall_sensitivity": float(recall[i]),
            "specificity": tn / (tn + fp) if tn + fp else None,
            "F1": float(f1[i]),
            "support": int(support[i]),
            "AUROC_ovr": float(roc_auc_score(y == c, p[:, i])) if valid else None,
            "AUPRC_ovr_average_precision": float(average_precision_score(y == c, p[:, i])) if valid else None,
        }
    all_classes = set(y) == set(CLASSES)
    return {
        "window_count": len(y),
        "class_distribution": class_counts(y),
        "class_order": CLASSES,
        "confusion_matrix_rows_true_columns_predicted": cm.tolist(),
        "per_class": per_class,
        "macro_F1": float(f1_score(y, predicted, labels=CLASSES, average="macro", zero_division=0)),
        "weighted_F1": float(f1_score(y, predicted, labels=CLASSES, average="weighted", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
        "macro_AUROC_ovr": float(roc_auc_score(y, p, labels=CLASSES, multi_class="ovr", average="macro"))
        if all_classes
        else None,
        "macro_AUPRC_ovr_average_precision": float(
            np.mean([per_class[str(c)]["AUPRC_ovr_average_precision"] for c in CLASSES])
        )
        if all_classes
        else None,
        "class_1_predicted_3": {
            "count": int(cm[0, 2]),
            "fraction_of_class_1": float(cm[0, 2] / cm[0].sum()) if cm[0].sum() else None,
        },
        "class_3_predicted_1": {
            "count": int(cm[2, 0]),
            "fraction_of_class_3": float(cm[2, 0] / cm[2].sum()) if cm[2].sum() else None,
        },
        "undefined_metric_policy": "Precision/recall/F1 use 0 when denominator is zero; AUROC/AP require both OVR outcomes; macro AUROC/AP require every native class. Inspect supports.",
    }


def qrs_usability(y, p):
    usable = np.asarray(y) != 3
    probability_usable = p[:, :2].sum(axis=1)
    predicted = probability_usable >= 0.5
    tn, fp, fn, tp = confusion_matrix(usable, predicted, labels=[False, True]).ravel()
    return {
        "name": "Derived QRS-usability classifier",
        "separate_model_trained": False,
        "definition": "Classes 1+2 usable for reliable QRS detection; class 3 not usable. P(usable)=P(1)+P(2).",
        "threshold": 0.5,
        "positive_class": "QRS usable",
        "class_order": ["not usable", "usable"],
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "sensitivity": float(tp / (tp + fn)),
        "specificity": float(tn / (tn + fp)),
        "F1": float(f1_score(usable, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(usable, predicted)),
        "AUROC": float(roc_auc_score(usable, probability_usable)),
        "AUPRC": float(average_precision_score(usable, probability_usable)),
        "unusable_predicted_usable": int(fp),
    }


def clustered_uncertainty(held, p, seed=2026):
    subjects = sorted(held.subject_id.unique())
    arrays = {s: np.flatnonzero(held.subject_id.to_numpy() == s) for s in subjects}
    y = held.quality_class.to_numpy(int)
    rng = np.random.default_rng(seed)
    scores, severe = [], []
    for _ in range(1000):
        ix = np.concatenate([arrays[s] for s in rng.choice(subjects, len(subjects), replace=True)])
        pred = 1 + p[ix].argmax(axis=1)
        scores.append(f1_score(y[ix], pred, labels=CLASSES, average="macro", zero_division=0))
        mask = y[ix] == 3
        if mask.any():
            severe.append(float(np.mean(pred[mask] == 1)))
    return {
        "method": "1000 subject-cluster bootstrap resamples, percentile 95% intervals",
        "seed": seed,
        "test_subjects": subjects,
        "macro_F1_95_percent_interval": np.quantile(scores, [0.025, 0.975]).tolist(),
        "class_3_to_1_fraction_95_percent_interval": np.quantile(severe, [0.025, 0.975]).tolist(),
        "resamples_with_class_3": len(severe),
        "limitation": "Only three independent held-out subjects; intervals are coarse and unstable. Correlated windows do not increase independent subject count. Missing-class bootstrap F1 uses fixed classes with zero support scored zero.",
    }
