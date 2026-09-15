"""Research-only Stage 0 and the single prespecified Stage-A baseline.

No application registration, production model loading, or Stage B.
"""

import warnings
from collections import Counter

import numpy as np
import pandas as pd
import sklearn
from scipy.special import expit
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

FEATURES = ("spectral_sqi", "detector_agreement_sqi", "template_correlation_mean")
MISSING_FLAGS = tuple(f"{name}_missing" for name in FEATURES)
ORDER = FEATURES + MISSING_FLAGS
FEATURE_VERSION = "ecg-sqi-v2.0"
DEVELOPMENT = ("100", "103", "105", "113", "114", "118", "123", "124", "125")
VALIDATION = ("121", "122", "126")
TEST = ("104", "111", "115")
THRESHOLD = 0.5
SKLEARN_VERSION = "1.9.0"
CONFIG = {
    "C": 1.0,
    "solver": "lbfgs",
    "l1_ratio": 0.0,
    "fit_intercept": True,
    "class_weight": None,
    "tol": 1e-8,
    "max_iter": 1000,
    "random_state": 20260914,
}


def stage0(raw, fs, timestamps=None, missing_sentinel=None):
    """Inspect received real numeric samples without centering/scaling/filtering.

    The native experiment accepts exactly round(10*fs) samples. Timestamp
    tolerance covers floating-point representation only, not acquisition jitter.
    Partial missingness takes precedence over constancy of the finite subset.
    """
    result = {
        "stage0_status": "cannot_evaluate",
        "reason": "invalid_input_or_timebase",
        "finite_fraction": None,
        "is_exact_constant": None,
        "duration_seconds": None,
    }
    try:
        values = np.asarray(raw)
        if values.ndim != 1 or values.dtype.kind not in "iuf":
            return result
        finite = np.isfinite(values)
        if missing_sentinel is not None:
            finite &= values != missing_sentinel
        count = int(finite.sum())
        result["finite_fraction"] = count / len(values) if len(values) else 0.0
        if count:
            kept = values[finite]
            result["is_exact_constant"] = bool(np.all(kept == kept[0]))
        rate = float(fs)
        if not np.isfinite(rate) or rate <= 0 or not np.isfinite(10 * rate):
            return result
        result["duration_seconds"] = len(values) / rate
        if timestamps is not None:
            times = np.asarray(timestamps)
            if times.shape != values.shape or times.dtype.kind not in "iuf" or not np.isfinite(times).all():
                return result
            if len(times) > 1:
                times = times.astype(np.float64)
                with np.errstate(over="ignore", invalid="ignore"):
                    intervals = np.diff(times)
                tolerance = 8 * np.finfo(float).eps * max(1.0, float(np.max(np.abs(times))), 1 / rate)
                if not np.isfinite(intervals).all() or not (intervals > 0).all():
                    return result
                if not np.allclose(intervals, 1 / rate, rtol=0, atol=tolerance):
                    return result
        if not count:
            result.update(stage0_status="signal_invalid", reason="no_information")
        elif count != len(values):
            result.update(reason="incomplete_nonfinite_input")
        elif result["is_exact_constant"]:
            result.update(stage0_status="signal_invalid", reason="constant_no_information")
        elif len(values) != round(10 * rate):
            result.update(reason="unsupported_duration")
        else:
            result.update(stage0_status="available", reason="signal_available")
    except (TypeError, ValueError, OverflowError):
        return result
    return result


def native_targets(labels):
    labels = np.asarray(labels)
    if not np.isin(labels, [1, 2, 3]).all():
        raise ValueError("Only unambiguous native C1/C2/C3 labels may form Stage-A targets")
    return (labels == 3).astype(int)


def values_and_patterns(frame):
    values = frame.loc[:, list(FEATURES)].to_numpy(dtype=float, copy=True)
    missing = np.isnan(values)
    patterns = np.array(["".join(str(int(v)) for v in row) for row in missing])
    return values, missing, patterns


def feature_support(values):
    finite = np.isfinite(values)
    lower = np.array([0.0, 0.0, -1.0])
    upper = np.ones(3)
    bad = np.isinf(values).any(axis=1) | (finite & ((values < lower) | (values > upper))).any(axis=1)
    reasons = np.full(len(values), "available", dtype=object)
    reasons[~finite.any(axis=1)] = "no_core_evidence"
    reasons[bad] = "unsupported_feature_value"
    return reasons


def eligible_mask(frame):
    return (
        frame.quality_class.isin([1, 2, 3])
        & frame.label_eligible.eq(True)
        & frame.stage0_status.eq("available")
    )


def subject_class_weights(subjects, target):
    subjects = np.asarray(subjects, dtype=str)
    target = np.asarray(target, dtype=int)
    if len(subjects) != len(target) or set(target) != {0, 1}:
        raise ValueError("Each fit requires both targets and matching subject IDs")
    counts = Counter(zip(subjects, target, strict=True))
    support = {y: len({s for s, c in counts if c == y}) for y in (0, 1)}
    weights = np.array([1 / (2 * support[y] * counts[(s, y)]) for s, y in zip(subjects, target, strict=True)])
    weights /= weights.mean()
    per_subject = {}
    for subject in sorted(set(subjects)):
        per_subject[subject] = {
            "raw_counts": {str(y): counts[(subject, y)] for y in (0, 1)},
            "weight_mass": {
                str(y): float(weights[(subjects == subject) & (target == y)].sum()) for y in (0, 1)
            },
            "weight_mass_fraction": float(weights[subjects == subject].sum() / weights.sum()),
        }
    summary = {
        "formula": "1/(2*S_y*n_subject_y), normalized to mean one inside this fit",
        "raw_windows": len(target),
        "raw_target_counts": {str(y): int((target == y).sum()) for y in (0, 1)},
        "contributing_subjects": {str(y): support[y] for y in (0, 1)},
        "class_weight_mass": {str(y): float(weights[target == y].sum()) for y in (0, 1)},
        "per_subject": per_subject,
        "mean_weight": float(weights.mean()),
        "effective_weighted_sample_size": float(weights.sum() ** 2 / np.square(weights).sum()),
    }
    return weights, summary


def transform(values, medians):
    """Natural numeric ranges and binary flags; no standardization or clamping."""
    missing = np.isnan(values)
    return np.column_stack([np.where(missing, medians, values), missing.astype(float)])


def fit_stage_a(frame, held_out_subjects=()):
    subjects = set(frame.subject_id.astype(str))
    if not subjects or not subjects <= set(DEVELOPMENT) or subjects.intersection(held_out_subjects):
        raise ValueError("Non-development or held-out subject entered a fit")
    if not eligible_mask(frame).all():
        raise ValueError("Stage-0 unavailable, unannotated or mixed row entered a fit")
    if set(frame.dataset_source) != {"BUT_QDB"} or set(frame.feature_version) != {FEATURE_VERSION}:
        raise ValueError("Unsupported source or feature version")
    values, missing, patterns = values_and_patterns(frame)
    entirely_missing = [FEATURES[i] for i in range(3) if missing[:, i].all()]
    if entirely_missing:
        raise ValueError(f"All-missing training feature: {entirely_missing}")
    if (feature_support(values) != "available").any():
        raise ValueError("Unsupported core feature evidence in fit; no silent repair or exclusion")
    medians = np.nanmedian(values, axis=0)
    target = native_targets(frame.quality_class)
    weights, weight_summary = subject_class_weights(frame.subject_id, target)
    if sklearn.__version__ != SKLEARN_VERSION:
        raise ValueError("Library version differs from the locked baseline")
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model = LogisticRegression(**CONFIG).fit(transform(values, medians), target, sample_weight=weights)
    if model.classes_.tolist() != [0, 1]:
        raise ValueError("Unexpected target ordering")
    state = {
        "model_status": "Research / Experimental",
        "deployed": False,
        "target_definition": "QRS unreliable: native BUT-QDB C3; usable: native C1/C2",
        "target_mapping": {"1": 0, "2": 0, "3": 1},
        "positive_target": "QRS unreliable",
        "feature_version": FEATURE_VERSION,
        "feature_names": list(FEATURES),
        "missing_indicators": list(MISSING_FLAGS),
        "feature_order": list(ORDER),
        "imputation_medians": medians.tolist(),
        "imputation_fit_subjects": sorted(subjects),
        "scaling": "none; natural [0,1], [0,1], [-1,1]; missing indicators binary and unstandardized",
        "coefficients": model.coef_[0].tolist(),
        "intercept": float(model.intercept_[0]),
        "training_subjects": sorted(subjects),
        "held_out_subjects": sorted(held_out_subjects),
        "observed_missing_patterns": sorted(set(patterns)),
        "missing_pattern_counts": dict(Counter(patterns)),
        "missingness_policy": "unseen patterns or all core evidence missing -> abstain; never missing=C3",
        "config": CONFIG.copy(),
        "penalty": "L2; sklearn 1.9 l1_ratio=0",
        "regularization_objective": "sum_i w_i*logistic_loss_i + ||beta||^2/(2*C); intercept unpenalized",
        "sklearn_version": sklearn.__version__,
        "converged": True,
        "iterations": model.n_iter_.tolist(),
        "threshold": THRESHOLD,
        "threshold_role": "descriptive only; explicitly requested; not selected",
        "calibration": "none; uncalibrated class-and-subject-weighted baseline probabilities",
        "weighting": weight_summary,
    }
    manual = expit(transform(values, medians) @ np.array(state["coefficients"]) + state["intercept"])
    if not np.allclose(manual, model.predict_proba(transform(values, medians))[:, 1], rtol=0, atol=1e-14):
        raise ValueError("Serialized inference differs from fitted estimator")
    return state


def score_features(state, frame):
    if state["feature_order"] != list(ORDER) or state["feature_version"] != FEATURE_VERSION:
        raise ValueError("Unsupported Stage-A artifact")
    if "feature_version" in frame and not frame.feature_version.eq(FEATURE_VERSION).all():
        raise ValueError("Unsupported input feature version")
    values, _, patterns = values_and_patterns(frame)
    reasons = feature_support(values)
    for i, pattern in enumerate(patterns):
        if reasons[i] == "available" and pattern not in state["observed_missing_patterns"]:
            reasons[i] = "unseen_missingness_pattern"
    probability = np.full(len(values), np.nan)
    use = reasons == "available"
    if use.any():
        expanded = transform(values[use], np.array(state["imputation_medians"]))
        probability[use] = expit(expanded @ np.array(state["coefficients"]) + state["intercept"])
    return probability, reasons, patterns


def assess_stage_a(raw, fs, state, timestamps=None, cached_features=None, missing_sentinel=None):
    """Offline research entry point; never fabricates probability after Stage-0 failure."""
    validity = stage0(raw, fs, timestamps, missing_sentinel)
    result = {**validity, "stage_a_status": "not_run", "p_qrs_unreliable": None, "predicted_unreliable": None}
    if validity["stage0_status"] != "available":
        return result
    if cached_features is None:
        from app.models import QualityConfig
        from app.quality.features import extract_features

        measured = extract_features(raw, fs, QualityConfig(window_seconds=10, powerline_frequency=50))
        cached_features = {
            name: measured[name].value if measured[name].available else None for name in FEATURES
        }
    frame = pd.DataFrame([{name: cached_features[name] for name in FEATURES}])
    probability, reasons, patterns = score_features(state, frame)
    result.update(stage_a_status=str(reasons[0]), missing_pattern=str(patterns[0]))
    if np.isfinite(probability[0]):
        result.update(
            p_qrs_unreliable=float(probability[0]), predicted_unreliable=bool(probability[0] >= THRESHOLD)
        )
    return result
