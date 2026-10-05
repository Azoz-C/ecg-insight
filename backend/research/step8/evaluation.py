"""Separate sigmoid calibration and frozen, domain-specific policy evaluation."""

import hashlib
from pathlib import Path

import numpy as np
from scipy.special import expit, logit

from research.step8.contracts import claim_final_patients, fingerprint, require, validate_manifest, write_new
from research.step8.experiment import meets_targets, policy_metrics, predict


def scores_for(rows, candidate):
    require(
        all(
            r.get("feature_provenance", {}).get("values_sha256") == fingerprint(r.get("features", {}))
            and r.get("feature_provenance", {}).get("waveform_sha256") == r["waveform_sha256"]
            for r in rows
        ),
        "feature_provenance_mismatch",
    )
    x = np.array([[r.get("features", {}).get(k, np.nan) for k in candidate["features"]] for r in rows], float)
    scores = predict(x, candidate["state"])
    for i, row in enumerate(rows):
        if (
            row.get("validity_status") != "available"
            or row.get("feature_version") != candidate["feature_version"]
        ):
            scores[i] = np.nan
    return scores


def labels_for(rows):
    return np.array(
        [{"readable": 0, "unreadable": 1, "uncertain": -1}[r["annotation"]["label"]] for r in rows]
    )


def apply_calibrator(scores, calibrator):
    return expit(calibrator["slope"] * logit(np.clip(scores, 1e-12, 1 - 1e-12)) + calibrator["intercept"])


def calibrate(candidate, manifest):
    # Inspect final cohort identity/roles only. Final labels cannot influence calibration.
    validate_manifest(manifest)
    rows = [r for r in manifest if r["role"] == "calibration"]
    validate_manifest(rows, require_labels=True, enforce_targets=True)
    development = [r for r in manifest if r["role"] == "development_pilot"]
    require(
        candidate["development_manifest_hash"] == fingerprint(development),
        "candidate_development_manifest_mismatch",
    )
    require(
        all(r.get("sampling_distribution") for r in rows), "calibration_sampling_distribution_not_documented"
    )
    p, y = scores_for(rows, candidate), labels_for(rows)
    use = np.isfinite(p) & (y >= 0)
    require(set(y[use]) == {0, 1} and np.ptp(p[use]) > 0, "insufficient_calibration_support")
    from sklearn.linear_model import LogisticRegression

    sigmoid = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, tol=1e-8).fit(
        logit(np.clip(p[use], 1e-12, 1 - 1e-12)).reshape(-1, 1), y[use]
    )
    calibrator = {
        "slope": float(sigmoid.coef_[0, 0]),
        "intercept": float(sigmoid.intercept_[0]),
        "method": "fixed sigmoid, L2 C=1, natural calibration sample weights",
    }
    require(calibrator["slope"] > 0, "nonmonotonic_calibration_rejected")
    calibrated = apply_calibrator(p, calibrator)
    candidates = []
    for threshold in np.unique(np.r_[0, calibrated[np.isfinite(calibrated)], 1]):
        metrics = policy_metrics(y, calibrated, float(threshold))
        if meets_targets(metrics):
            candidates.append(
                (metrics["readable_clearance"], metrics["unreadable_warning_rate"], float(threshold), metrics)
            )
    if not candidates:
        return {
            "status": "no_acceptable_operating_point",
            "promotion_allowed": False,
            "calibrator": calibrator,
        }
    _, _, threshold, metrics = max(candidates, key=lambda v: (v[0], v[1], -v[2]))
    bins = []
    for a, b in zip(np.linspace(0, 1, 11)[:-1], np.linspace(0, 1, 11)[1:]):
        selected = use & (calibrated >= a) & (calibrated < b if b < 1 else calibrated <= b)
        bins.append(
            {
                "start": float(a),
                "end": float(b),
                "n": int(selected.sum()),
                "mean_probability": float(calibrated[selected].mean()) if selected.any() else None,
                "observed_unreadability": float(y[selected].mean()) if selected.any() else None,
            }
        )
    return {
        "status": "ready_for_frozen_evaluation",
        "promotion_allowed": False,
        "candidate_hash": fingerprint(candidate),
        "calibrator": calibrator,
        "threshold": threshold,
        "metrics": metrics,
        "reliability_bins": bins,
        "calibration_manifest_hash": fingerprint(rows),
        "calibration_domains": sorted({r["domain"] for r in rows}),
        "sampling_distributions": sorted({r["sampling_distribution"] for r in rows}),
    }


def code_hashes():
    root = Path(__file__).resolve().parents[2]
    paths = list(Path(__file__).parent.glob("*.py")) + list((root / "app/quality").glob("*.py"))
    paths.append(root / "research/stage7a3_features.py")
    return {
        str(p.relative_to(root)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paths)
    }


def dependency_versions():
    import platform
    from importlib.metadata import version

    return {
        "python": platform.python_version(),
        **{p: version(p) for p in ("numpy", "scipy", "scikit-learn", "wfdb")},
    }


def freeze(candidate, calibration, manifest, path):
    validate_manifest(manifest)
    require(
        calibration["status"] == "ready_for_frozen_evaluation"
        and calibration["candidate_hash"] == fingerprint(candidate),
        "calibration_gate_not_passed",
    )
    require(
        candidate["development_manifest_hash"]
        == fingerprint([r for r in manifest if r["role"] == "development_pilot"]),
        "development_manifest_changed_after_fitting",
    )
    require(
        calibration["calibration_manifest_hash"]
        == fingerprint([r for r in manifest if r["role"] == "calibration"]),
        "calibration_manifest_changed",
    )
    final = [r for r in manifest if r["role"] == "final"]
    validate_manifest(final, enforce_targets=True)
    domains = {r["domain"] for r in final}
    dev_domains = {r["domain"] for r in manifest if r["role"] == "development_pilot"}
    held_out = domains - dev_domains - set(calibration["calibration_domains"])
    require(
        len(domains) >= 2 and bool(held_out) and bool(domains & dev_domains),
        "two_domains_including_withheld_acquisition_required",
    )
    for domain in domains:
        require(
            len({r["patient_group"] for r in final if r["domain"] == domain}) >= 20,
            "insufficient_domain_patient_support",
        )
    result = {
        "version": 1,
        "candidate": candidate,
        "calibration": calibration,
        "manifest_hash": fingerprint(manifest),
        "final_manifest_hash": fingerprint(final),
        "code_hashes": code_hashes(),
        "dependency_versions": dependency_versions(),
        "domain_roles": {d: "withheld" if d in held_out else "development_acquisition" for d in domains},
        "policy": {
            "unreadable_warning_target": 0.95,
            "readable_clearance_target": 0.70,
            "bootstrap_seed": 20260916,
            "bootstrap_repetitions": 2000,
            "minimum_class_patients": 10,
        },
    }
    write_new(path, result)
    return result


def clustered_report(rows, scores, threshold, repetitions=2000):
    y = labels_for(rows)
    people = np.array([r["patient_group"] for r in rows])
    ids = sorted(set(people))
    metrics = policy_metrics(y, scores, threshold)
    individual = {p: policy_metrics(y[people == p], scores[people == p], threshold) for p in ids}
    keys = ("unreadable_warning_rate", "readable_clearance")
    means = {
        k: float(np.mean([m[k] for m in individual.values() if m[k] is not None]))
        if any(m[k] is not None for m in individual.values())
        else None
        for k in keys
    }
    report = {
        "pooled": metrics,
        "equal_patient": means,
        "patients": len(ids),
        "bounds": {},
        "status": "inconclusive",
        "reference_uncertain": int((y < 0).sum()),
    }
    rng = np.random.default_rng(20260916)
    for key in keys:
        supported = [p for p, m in individual.items() if m[key] is not None]
        rates = [individual[p][key] for p in supported]
        if len(supported) < 10 or np.ptp(rates) == 0:
            report["bounds"][key] = {
                "status": "inconclusive_sparse_or_degenerate",
                "supporting_patients": len(supported),
                "lower_95": None,
            }
            continue
        # Resample complete patient clusters, never independent windows.
        statistics = []
        for _ in range(repetitions):
            sampled = rng.choice(ids, len(ids), replace=True)
            indices = np.concatenate([np.flatnonzero(people == p) for p in sampled])
            value = policy_metrics(y[indices], scores[indices], threshold)[key]
            if value is not None:
                statistics.append(value)
        lower = (
            float(np.quantile(statistics, 0.05))
            if len(statistics) >= 0.95 * repetitions and np.ptp(statistics) > 0
            else None
        )
        report["bounds"][key] = {
            "status": "estimated" if lower is not None else "inconclusive_degenerate",
            "lower_95": lower,
            "supporting_patients": len(supported),
        }
    if meets_targets(metrics):
        report["status"] = "preliminary_support"
        if all(
            report["bounds"][k]["lower_95"] is not None and report["bounds"][k]["lower_95"] >= target
            for k, target in zip(keys, (0.95, 0.70))
        ):
            report["status"] = "confirmed_for_tested_domain"
        elif any(report["bounds"][k]["lower_95"] is None for k in keys):
            report["status"] = "inconclusive"
    else:
        report["status"] = "targets_not_met"
    return report


def evaluate_frozen(frozen, manifest, output_path):
    if Path(output_path).exists():
        raise FileExistsError("Final evaluation output already exists")
    require(frozen["code_hashes"] == code_hashes(), "frozen_code_changed")
    require(frozen["dependency_versions"] == dependency_versions(), "frozen_dependencies_changed")
    require(frozen["manifest_hash"] == fingerprint(manifest), "frozen_manifest_changed")
    validate_manifest(manifest)
    rows = [r for r in manifest if r["role"] == "final"]
    validate_manifest(rows, require_labels=True, enforce_targets=True)
    claim_final_patients(rows, fingerprint(frozen))
    # Exclusive claim is written BEFORE scoring: failure cannot quietly reuse this final test.
    claim = Path(output_path).with_suffix(".consumed.json")
    write_new(
        claim,
        {
            "frozen_hash": fingerprint(frozen),
            "manifest_hash": fingerprint(manifest),
            "status": "final_evaluation_started_no_retuning",
        },
    )
    p = apply_calibrator(scores_for(rows, frozen["candidate"]), frozen["calibration"]["calibrator"])
    threshold = frozen["calibration"]["threshold"]
    domains = {}
    for domain in sorted({r["domain"] for r in rows}):
        indices = [i for i, r in enumerate(rows) if r["domain"] == domain]
        domains[domain] = clustered_report([rows[i] for i in indices], p[indices], threshold)
    strata = {}
    for field in ("artifact", "lead_id", "rhythm", "missingness", "partial_contamination"):
        for value in sorted({str(r.get(field, "unspecified")) for r in rows}):
            indices = [i for i, r in enumerate(rows) if str(r.get(field, "unspecified")) == value]
            strata[field + ":" + value] = clustered_report([rows[i] for i in indices], p[indices], threshold)
    result = {
        "status": "scientific_gate_passed"
        if all(d["status"] == "confirmed_for_tested_domain" for d in domains.values())
        else "not_promoted",
        "domains": domains,
        "overall": clustered_report(rows, p, threshold),
        "strata": strata,
        "frozen_hash": fingerprint(frozen),
        "measurement_utility_gate": "pending",
        "integration_gate": "pending",
    }
    write_new(output_path, result)
    return result
