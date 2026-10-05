"""One bounded, patient-grouped B/C experiment; no hyperparameter search."""

import numpy as np
from scipy.special import expit

from research.step8.contracts import fingerprint, require, validate_manifest, write_new
from research.step8.features import ADDITIONS, B_FEATURES, FEATURE_VERSION

CONFIG = {
    "C": 1.0,
    "solver": "lbfgs",
    "tol": 1e-8,
    "max_iter": 1000,
    "random_state": 20260914,
    "l1_ratio": 0.0,
    "fit_intercept": True,
    "class_weight": None,
}


def transform(values, state):
    values = np.asarray(values, float)
    require(
        values.ndim == 2 and values.shape[1] == len(state["medians"]) and not np.isinf(values).any(),
        "invalid_feature_matrix",
    )
    missing = np.isnan(values)
    imputed = np.where(missing, state["medians"], values)
    return np.column_stack([(imputed - state["means"]) / state["scales"], missing.astype(float)])


def fit_model(values, labels, patients):
    # Pure numerical helper for synthetic tests. Patient runner gates precede this call.
    import warnings

    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression

    values, labels, patients = np.asarray(values, float), np.asarray(labels, int), np.asarray(patients)
    require(set(labels) == {0, 1}, "both_reference_classes_required")
    require(
        not np.isnan(values).all(axis=0).any() and not np.isinf(values).any(), "unsupported_training_features"
    )
    medians = np.nanmedian(values, axis=0)
    imputed = np.where(np.isnan(values), medians, values)
    scales = imputed.std(axis=0)
    state = {
        "medians": medians.tolist(),
        "means": imputed.mean(axis=0).tolist(),
        "scales": np.where(scales == 0, 1, scales).tolist(),
        "patterns": np.unique(np.isnan(values).astype(int), axis=0).tolist(),
    }
    weights = np.zeros(len(labels))
    for cls in (0, 1):
        people = np.unique(patients[labels == cls])
        for person in people:
            use = (labels == cls) & (patients == person)
            weights[use] = len(labels) / (2 * len(people) * use.sum())
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        fitted = LogisticRegression(**CONFIG).fit(transform(values, state), labels, sample_weight=weights)
    state.update(
        coefficients=fitted.coef_[0].tolist(),
        intercept=float(fitted.intercept_[0]),
        effective_weight_support=float(weights.sum() ** 2 / (weights @ weights)),
        config=CONFIG,
    )
    return state


def predict(values, state):
    values = np.asarray(values, float)
    p = expit(transform(values, state) @ state["coefficients"] + state["intercept"])
    supported = np.array([pattern.tolist() in state["patterns"] for pattern in np.isnan(values).astype(int)])
    supported &= ~np.isnan(values).all(axis=1)
    return np.where(supported, p, np.nan)


def policy_metrics(labels, scores, threshold=0.5):
    labels, scores = np.asarray(labels), np.asarray(scores, float)
    known = np.isin(labels, [0, 1])
    scored = np.isfinite(scores)
    review = ~np.isfinite(scores)
    detection = scored & (scores >= threshold)
    clear = scored & ~detection
    unreadable, readable = labels == 1, labels == 0
    ratio = lambda mask, base: float((mask & base).sum() / base.sum()) if base.sum() else None
    return {
        "n": len(labels),
        "explicit_detections": int(detection.sum()),
        "review": int(review.sum()),
        "unreadable_detected": int((detection & unreadable).sum()),
        "unreadable_review": int((review & unreadable).sum()),
        "false_clearance": int((clear & unreadable).sum()),
        "readable_unnecessary_warning_or_review": int(((detection | review) & readable).sum()),
        "unreadable_warning_rate": ratio(detection | review, unreadable),
        "readable_clearance": ratio(clear, readable),
        "coverage": float(scored.mean()) if len(labels) else 0,
        "classifier_sensitivity": ratio(detection, unreadable & scored),
        "classifier_specificity": ratio(clear, readable & scored),
        "brier": float(np.mean((scores[scored & known] - labels[scored & known]) ** 2))
        if (scored & known).any()
        else None,
        "uncertain_reference": int((~known).sum()),
    }


def meets_targets(metrics):
    return (
        metrics["unreadable_warning_rate"] is not None
        and metrics["readable_clearance"] is not None
        and metrics["unreadable_warning_rate"] >= 0.95
        and metrics["readable_clearance"] >= 0.70
    )


def run_experiment(manifest, mechanism_review, claim_path=None):
    # All identities participate in leakage checks; only development labels are inspected.
    validate_manifest(manifest)
    rows = [r for r in manifest if r["role"] == "development_pilot"]
    validate_manifest(rows, require_labels=True, enforce_targets=True)
    require(
        mechanism_review.get("version") == 1
        and mechanism_review.get("qualified_review_complete") is True
        and bool(mechanism_review.get("evidence_hashes"))
        and all(mechanism_review.get("feature_mechanisms", {}).get(k) for k in ADDITIONS),
        "observed_failure_mechanisms_not_reviewed",
    )
    require(bool(rows), "no_development_pilot")
    require(
        all(r.get("feature_version") == FEATURE_VERSION and bool(r.get("feature_provenance")) for r in rows),
        "missing_feature_provenance",
    )
    require(
        all(
            r["feature_provenance"].get("values_sha256") == fingerprint(r.get("features", {}))
            and r["feature_provenance"].get("waveform_sha256") == r["waveform_sha256"]
            for r in rows
        ),
        "feature_provenance_mismatch",
    )
    if claim_path is not None:
        write_new(
            claim_path,
            {
                "manifest_hash": fingerprint(manifest),
                "mechanism_review_hash": fingerprint(mechanism_review),
                "status": "bounded_experiment_started",
                "config": CONFIG,
            },
        )
    y = np.array([{"readable": 0, "unreadable": 1, "uncertain": -1}[r["annotation"]["label"]] for r in rows])
    patients = np.array([r["patient_group"] for r in rows])
    available = np.array([r.get("validity_status") == "available" for r in rows])
    fit = available & (y >= 0)
    results, predictions, fitted = {}, {}, {}
    for family, names in (("B", B_FEATURES), ("C", B_FEATURES + ADDITIONS)):
        values = np.array([[r.get("features", {}).get(k, np.nan) for k in names] for r in rows], dtype=float)
        # Finite feature evidence from at least three patients in each class.
        require(
            all(
                len(set(patients[fit & (y == c) & np.isfinite(values[:, i])])) >= 3
                for i in range(len(names))
                for c in (0, 1)
            ),
            "inadequate_feature_patient_class_support_" + family,
        )
        oof = np.full(len(rows), np.nan)
        folds = []
        for patient in sorted(set(patients)):
            train, test = fit & (patients != patient), available & (patients == patient)
            state = fit_model(values[train], y[train], patients[train])
            oof[test] = predict(values[test], state)
            folds.append(
                {
                    "held_out_patient": patient,
                    "training_patients": sorted(set(patients[train])),
                    "preprocessing": state,
                }
            )
        results[family] = {
            "pooled": policy_metrics(y, oof),
            "per_patient": {
                p: policy_metrics(y[patients == p], oof[patients == p]) for p in sorted(set(patients))
            },
            "folds": folds,
        }
        predictions[family] = [float(p) if np.isfinite(p) else None for p in oof]
        fitted[family] = (values, names)
    bm, cm = results["B"]["pooled"], results["C"]["pooled"]
    deficit = lambda m: (
        max(0, 0.95 - (m["unreadable_warning_rate"] or 0)) + max(0, 0.70 - (m["readable_clearance"] or 0))
    )
    improvement = deficit(cm) < deficit(bm) or (
        meets_targets(cm) and meets_targets(bm) and cm["readable_clearance"] > bm["readable_clearance"]
    )
    regressions = [
        p
        for p in results["B"]["per_patient"]
        if any(
            results["B"]["per_patient"][p][k] is not None
            and results["C"]["per_patient"][p][k] is not None
            and results["C"]["per_patient"][p][k] < results["B"]["per_patient"][p][k]
            for k in ("unreadable_warning_rate", "readable_clearance")
        )
    ]
    selected = "C" if improvement and not regressions else "B"
    candidate = None
    if meets_targets(results[selected]["pooled"]):
        values, names = fitted[selected]
        candidate = {
            "family": selected,
            "feature_version": FEATURE_VERSION,
            "features": names,
            "state": fit_model(values[fit], y[fit], patients[fit]),
            "development_manifest_hash": fingerprint(rows),
            "mechanism_review_hash": fingerprint(mechanism_review),
            "status": "development_only_not_promoted",
        }
    return {
        "status": "candidate_for_separate_calibration" if candidate else "development_targets_not_met",
        "selected": selected if candidate else None,
        "candidate": candidate,
        "results": results,
        "oof_predictions": predictions,
        "patient_regressions_C": regressions,
        "selection_rule": "Fixed 0.5 OOF policy; reduce target shortfall, then improve readable clearance if both pass. Any patient rate regression retains B; ties retain B.",
        "manifest_sha256": fingerprint(manifest),
        "no_hyperparameter_search": True,
    }
