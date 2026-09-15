"""Prespecified development-only A/B LOSO; run once via python -m research.stage7a3a_experiment.

No final model export, alternative fit, external data access or runtime registration.
"""

import csv
import hashlib
import json
import time
import warnings
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.special import expit
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from threadpoolctl import threadpool_limits

from research.prepare_butqdb import annotation_streams, complete_windows, sha256_file
from research.stage7a3_features import METHOD, clifford_bas_sqi, synthetic_sanity_results
from research.stage7a_model import (
    CONFIG,
    DEVELOPMENT,
    FEATURES,
    SKLEARN_VERSION,
    stage0,
    subject_class_weights,
)

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "backend/research"
OUTPUT = BASE / "results/step7a3a-stagea-feature-redesign.json"
CACHE = BASE / "models/butqdb-sqi-v2-research.features.csv"
FAMILIES = {"A": list(FEATURES), "B": [*FEATURES, "clifford_bas_sqi", "kurtosis_sqi"]}
FROZEN = {
    "stage7a-qrs-usability-logistic-research.json": "959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb",
    "butqdb-sqi-v2-research.json": "a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794",
    "challenge2017-noise-sqi-v1.json": "9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a",
    "challenge2011-sqi-v2-research.json": "0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031",
}


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


def save(result, exclusive=False):
    with OUTPUT.open("x" if exclusive else "w", encoding="utf-8") as stream:
        json.dump(clean(result), stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def standardized_arrays(training, held_out):
    """Unweighted population SD after training-only median imputation; flags unscaled."""
    if np.isnan(training).all(axis=0).any():
        raise ValueError("all_missing_training_feature")
    if np.isinf(training).any() or np.isinf(held_out).any():
        raise ValueError("infinite_feature_value")
    medians = np.nanmedian(training, axis=0)
    imputed = np.where(np.isnan(training), medians, training)
    mean, sd = imputed.mean(axis=0), imputed.std(axis=0, ddof=0)
    safe_sd = np.where(sd == 0, 1.0, sd)

    def transform(values):
        missing = np.isnan(values)
        return np.column_stack(((np.where(missing, medians, values) - mean) / safe_sd, missing.astype(float)))

    return (
        transform(training),
        transform(held_out),
        {
            "medians": medians,
            "means": mean,
            "population_sd": sd,
            "effective_sd": safe_sd,
            "zero_sd_columns": np.flatnonzero(sd == 0),
        },
    )


def metric(frame, label):
    usable = frame["quality_class"].isin([1, 2])
    y = frame["quality_class"].eq(3).to_numpy(int)
    p = frame[f"p_{label}"].to_numpy(float)
    use = np.isfinite(p)
    truth, score = y[use], p[use]
    prediction = score >= 0.5
    tp, fn = int((prediction & (truth == 1)).sum()), int((~prediction & (truth == 1)).sum())
    fp, tn = int((prediction & (truth == 0)).sum()), int((~prediction & (truth == 0)).sum())
    ratio = lambda n, d: n / d if d else None
    sensitivity, specificity = ratio(tp, tp + fn), ratio(tn, tn + fp)
    return {
        "usable_support": int(usable.sum()),
        "C3_support": int(y.sum()),
        "selected": len(frame),
        "scored": int(use.sum()),
        "stage0_exclusions": int(frame.stage0_status.ne("available").sum()),
        "abstentions": int((frame.stage0_status.eq("available") & ~use).sum()),
        "scored_C3": tp + fn,
        "scored_usable": tn + fp,
        "TP": tp,
        "FN": fn,
        "FP": fp,
        "TN": tn,
        "sensitivity": sensitivity,
        "specificity": specificity,
        "balanced_accuracy": (sensitivity + specificity) / 2
        if sensitivity is not None and specificity is not None
        else None,
        "precision": ratio(tp, tp + fp),
        "NPV": ratio(tn, tn + fn),
        "F1": ratio(2 * tp, 2 * tp + fp + fn),
        "AUROC": roc_auc_score(truth, score) if len(set(truth)) == 2 else None,
        "AUPRC": average_precision_score(truth, score) if len(set(truth)) == 2 else None,
        "Brier": brier_score_loss(truth, score) if use.any() else None,
        "log_loss": log_loss(truth, score, labels=[0, 1]) if use.any() else None,
    }


def distribution(values):
    finite = values[np.isfinite(values)]
    q = np.quantile(finite, [0.1, 0.5, 0.9]) if len(finite) else [None] * 3
    return {
        "N_finite": len(finite),
        "N_missing": len(values) - len(finite),
        "p10": q[0],
        "median": q[1],
        "p90": q[2],
    }


def load_development():
    # The immutable cache contains all partitions. Inspect only the subject-key
    # prefix of serialized lines; parse feature/label fields only for development.
    selected = []
    with CACHE.open(encoding="utf-8", newline="") as stream:
        header = next(csv.reader([next(stream)]))
        assert header[:3] == ["dataset_source", "subject_id", "recording_id"]
        keep = [
            "dataset_source",
            "subject_id",
            "recording_id",
            "start_sample",
            "end_sample",
            "sampling_rate",
            "quality_class",
            "feature_version",
            "input_finite",
            *FEATURES,
            "baseline_wander_ratio",
            "kurtosis_sqi",
        ]
        indices = {name: header.index(name) for name in keep}
        for cache_row, line in enumerate(stream):
            if line.split(",", 2)[1] not in DEVELOPMENT:
                continue
            cells = next(csv.reader([line]))
            row = {name: cells[index] for name, index in indices.items()}
            row["cache_row"] = cache_row
            selected.append(row)
    frame = pd.DataFrame(selected)
    for col in ["start_sample", "end_sample", "sampling_rate", "quality_class"]:
        frame[col] = pd.to_numeric(frame[col])
    for col in [*FEATURES, "baseline_wander_ratio", "kurtosis_sqi"]:
        frame[col] = frame[col].map(lambda v: float(v) if v else np.nan)
    assert set(frame.subject_id) == set(DEVELOPMENT)
    assert frame.input_finite.eq("True").all()
    assert frame.feature_version.eq("ecg-sqi-v2.0").all() and frame.dataset_source.eq("BUT_QDB").all()
    assert frame.sampling_rate.eq(1000).all() and frame.quality_class.isin([1, 2, 3]).all()
    assert not frame.duplicated(["recording_id", "start_sample", "end_sample"]).any()
    return frame.sort_values(["subject_id", "recording_id", "start_sample"]).reset_index(drop=True)


def add_baseline(frame, audit):
    checks = []
    frame["clifford_bas_sqi"] = np.nan
    frame["stage0_status"] = "not_checked"
    frame["stage0_reason"] = "not_checked"
    with zipfile.ZipFile(audit["archive"]) as archive:
        for record in audit["records"]:
            if record["subject_id"] not in DEVELOPMENT:
                continue
            rid, member = record["recording_id"], record["dat_member"]
            rows = frame[frame.recording_id.eq(rid)]
            header = archive.read(member.replace(".dat", ".hea")).decode().splitlines()
            first, signal = header[0].split(), header[1].split()
            assert first[1:4] == ["1", "1000", str(record["sample_count"])] and signal[1] == "16"
            gain_part, unit = signal[2].split("/")
            gain = float(gain_part.split("(")[0])
            baseline = int(gain_part.split("(")[1].rstrip(")"))
            assert unit == "uV" and gain > 0
            streams = annotation_streams(
                archive.read(member.replace("_ECG.dat", "_ANN.csv")), record["sample_count"]
            )
            windows = complete_windows(streams[3], 10000)
            assert windows == list(
                rows[["start_sample", "end_sample", "quality_class"]].itertuples(index=False, name=None)
            )
            # DEFLATE must be advanced through intervening bytes. These bytes are
            # hashed/discarded; only selected native windows are decoded, no temp DAT.
            digest, offset = hashlib.sha256(), 0
            with archive.open(member) as source:
                for index, row in rows.iterrows():
                    target = int(row.start_sample) * 2
                    while offset < target:
                        chunk = source.read(min(1024 * 1024, target - offset))
                        assert chunk
                        digest.update(chunk)
                        offset += len(chunk)
                    payload = source.read(20000)
                    assert len(payload) == 20000
                    digest.update(payload)
                    offset += len(payload)
                    raw = np.frombuffer(payload, dtype="<i2")
                    validity = stage0(raw, 1000, missing_sentinel=-32768)
                    frame.at[index, "stage0_status"] = validity["stage0_status"]
                    frame.at[index, "stage0_reason"] = validity["reason"]
                    if validity["stage0_status"] == "available":
                        physical = (raw.astype(float) - baseline) / gain
                        value = clifford_bas_sqi(physical, 1000)
                        frame.at[index, "clifford_bas_sqi"] = value.value if value.available else np.nan
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
                    offset += len(chunk)
            assert (
                offset == 2 * record["sample_count"] and digest.hexdigest() == record["expected_dat_sha256"]
            )
            checks.append(
                {
                    "record": rid,
                    "subject": record["subject_id"],
                    "windows": len(rows),
                    "dat_sha256": digest.hexdigest(),
                    "CRC_at_EOF": True,
                    "native_consensus_windows_match_cache": True,
                    "gain": gain,
                    "baseline": baseline,
                }
            )
            print(f"basSQI {rid}: {len(rows)} native windows, payload integrity verified", flush=True)
    return checks


def run():
    if OUTPUT.exists():
        raise FileExistsError("Refusing to overwrite/repeat this experiment")
    sanity = synthetic_sanity_results()  # BEFORE any dataset examples.
    assert sklearn.__version__ == SKLEARN_VERSION
    protected_paths = [BASE / "models" / name for name in FROZEN]
    protected_paths += [
        ROOT / "backend/app/quality/spectral.py",
        ROOT / "backend/app/quality/features.py",
        ROOT / "backend/app/quality/common.py",
        BASE / "stage7a_model.py",
        ROOT / "docs/step7a3-stagea-feature-redesign.md",
        BASE / "results/step7a3-stagea-feature-redesign.json",
    ]
    protected = {str(p.relative_to(ROOT)): sha256_file(p) for p in protected_paths}
    for name, digest in FROZEN.items():
        assert protected[str((BASE / "models" / name).relative_to(ROOT))] == digest
    code = {
        str(p.relative_to(ROOT)): sha256_file(p)
        for p in [
            Path(__file__),
            BASE / "stage7a3_features.py",
            ROOT / "backend/tests/test_stage7a3_features.py",
            ROOT / "backend/app/quality/spectral.py",
            ROOT / "backend/app/quality/features.py",
            ROOT / "backend/app/quality/common.py",
            BASE / "stage7a_model.py",
        ]
    }
    result = {
        "status": "locked_before_any_fit",
        "synthetic_sanity": sanity,
        "fits_run": 0,
        "protocol": {
            "locked_utc": datetime.now(UTC).isoformat(),
            "subjects": DEVELOPMENT,
            "target": {"1": 0, "2": 0, "3": 1},
            "features": FAMILIES,
            "expanded_feature_order": {k: v + [f + "_missing" for f in v] for k, v in FAMILIES.items()},
            "baseline_formula": "1-P(0,1 Hz)/P(0,40 Hz)",
            "baseline_method": METHOD,
            "PSD": "Native 1000 Hz; constant detrend, periodic Hann, min(N,round(4*fs)) rounded down even; 50% overlap; density; existing endpoint interpolation/trapezoidal band_power; no high-pass/resampling/clipping",
            "kurtosis": "Existing cached scipy.stats.kurtosis(raw,fisher=False,bias=True); Pearson m4/m2^2, no prior filtering",
            "imputation": "Training-only finite median per continuous feature; all-missing fold/model unable to fit",
            "scaling": "Unweighted training-only mean and population SD ddof=0 after imputation; SD=0 replaced with 1; missing flags unscaled for all features",
            "missingness": "Explicit indicator for every continuous feature. Unseen held-out patterns abstain, as in Stage 7A; no class inferred from missingness",
            "weighting": "Existing subject_class_weights: 1/(2*S_y*n_subject_y), normalized mean 1 inside each training fold; identical A/B weights",
            "logistic": CONFIG,
            "penalty": "L2 via sklearn 1.9 l1_ratio=0",
            "threshold": 0.5,
            "fold_order": DEVELOPMENT,
            "fit_count_planned": 18,
            "final_fit": False,
            "code_sha256": code,
            "protected_before": protected,
            "metrics": "Scored-row metrics with native support/exclusion/abstention counts; macro sensitivity over C3 subjects, specificity over usable subjects, BA over both-class subjects; AUPRC=average precision",
            "coefficient_sign_rule": "Exact coefficient signs; ordered flips count transitions between nonzero signs in prespecified fold order (order-dependent descriptive count), also report positive/negative/zero fold counts",
            "correlation": "Pearson pairwise finite, descriptive after all fits; development pooled and each training fold; no model changes",
            "software": {
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scipy": scipy.__version__,
                "sklearn": sklearn.__version__,
            },
        },
    }
    save(result, exclusive=True)
    started = time.monotonic()
    metadata = json.loads(CACHE.with_suffix(".metadata.json").read_text())
    audit_path = BASE / "reports/butqdb-label-audit.json"
    assert sha256_file(CACHE) == metadata["feature_file_sha256"]
    assert sha256_file(audit_path) == metadata["label_audit_sha256"]
    audit = json.loads(audit_path.read_text())  # Provenance metadata, no external examples.
    archive_path = Path(audit["archive"])
    archive_stat = (archive_path.stat().st_size, archive_path.stat().st_mtime_ns)
    assert archive_stat[0] == audit["archive_bytes"]
    frame = load_development()
    result["cache_sha256"] = metadata["feature_file_sha256"]
    result["source_checks"] = add_baseline(frame, audit)
    result["native_support"] = (
        frame.groupby(["subject_id", "quality_class"]).size().unstack(fill_value=0).to_dict("index")
    )
    result["stage0"] = dict(Counter(frame.stage0_status))
    assert frame.stage0_status.eq("available").all(), "Investigate unexpected Stage-0 change before fitting"
    assert len(frame) == 23061
    result["development_windows"] = len(frame)
    result["feature_rows_sha256"] = hashlib.sha256(frame.to_csv(index=False).encode()).hexdigest()
    result["prepared_utc"] = datetime.now(UTC).isoformat()
    result["status"] = "features_ready_before_fits"
    save(result)
    folds = []
    for label in FAMILIES:
        frame[f"p_{label}"] = np.nan
        frame[f"status_{label}"] = "not_run"
        frame[f"pattern_{label}"] = ""
    with threadpool_limits(limits=1):
        for held in DEVELOPMENT:
            train = frame[frame.subject_id.ne(held)]
            test = frame[frame.subject_id.eq(held)]
            assert set(train.subject_id) == set(DEVELOPMENT) - {held}
            weights, weighting = subject_class_weights(
                train.subject_id, train.quality_class.eq(3).astype(int)
            )
            fold = {
                "held_out": held,
                "training_subjects": sorted(set(train.subject_id)),
                "weighting": weighting,
                "training_cache_rows_sha256": hashlib.sha256(
                    train.cache_row.to_numpy(dtype="<i8").tobytes()
                ).hexdigest(),
                "models": {},
            }
            for label, features in FAMILIES.items():
                a, b = train[features].to_numpy(float), test[features].to_numpy(float)
                assert not np.isinf(a).any() and not np.isinf(b).any()
                patterns = lambda v: np.array(["".join(map(str, r.astype(int))) for r in np.isnan(v)])
                pa, pb = patterns(a), patterns(b)
                frame.loc[test.index, f"pattern_{label}"] = pb
                if np.isnan(a).all(axis=0).any():
                    fold["models"][label] = {
                        "status": "unable_to_fit",
                        "reason": "all_missing_training_feature",
                    }
                    frame.loc[test.index, f"status_{label}"] = "fold_unable_to_fit"
                    continue
                x, z, preprocessing = standardized_arrays(a, b)
                fit_started = datetime.now(UTC).isoformat()
                with warnings.catch_warnings():
                    warnings.simplefilter("error", ConvergenceWarning)
                    model = LogisticRegression(**CONFIG).fit(
                        x, train.quality_class.eq(3).to_numpy(int), sample_weight=weights
                    )
                result["fits_run"] += 1
                score = model.predict_proba(z)[:, 1]
                assert model.classes_.tolist() == [0, 1]
                assert np.allclose(score, expit(z @ model.coef_[0] + model.intercept_[0]), rtol=0, atol=1e-14)
                supported = np.isin(pb, np.unique(pa))
                score[~supported] = np.nan
                frame.loc[test.index, f"p_{label}"] = score
                frame.loc[test.index, f"status_{label}"] = np.where(
                    supported, "available", "unseen_missingness_pattern"
                )
                fold["models"][label] = {
                    "status": "fit_complete",
                    "fit_started_utc": fit_started,
                    "features": features,
                    "preprocessing": preprocessing,
                    "observed_training_patterns": sorted(set(pa)),
                    "coefficients": model.coef_[0],
                    "intercept": model.intercept_[0],
                    "iterations": model.n_iter_,
                    "metrics": metric(frame.loc[test.index], label),
                }
            folds.append(fold)
            result["folds"] = folds
            save(result)
            print(
                f"LOSO {held}: A FN/FP {fold['models']['A'].get('metrics', {}).get('FN')}/{fold['models']['A'].get('metrics', {}).get('FP')}; B FN/FP {fold['models']['B'].get('metrics', {}).get('FN')}/{fold['models']['B'].get('metrics', {}).get('FP')}",
                flush=True,
            )
    result["pooled"] = {label: metric(frame, label) for label in FAMILIES}
    result["per_subject"] = {
        s: {label: metric(frame[frame.subject_id.eq(s)], label) for label in FAMILIES} for s in DEVELOPMENT
    }
    result["macro"] = {}
    for label in FAMILIES:
        result["macro"][label] = {}
        for key in ["sensitivity", "specificity", "balanced_accuracy"]:
            values = {
                s: result["per_subject"][s][label][key]
                for s in DEVELOPMENT
                if result["per_subject"][s][label][key] is not None
            }
            result["macro"][label][key] = {"mean": np.mean(list(values.values())), "subjects": list(values)}
    result["new_feature_distributions"] = []
    for (subject, cls), part in frame.groupby(["subject_id", "quality_class"]):
        result["new_feature_distributions"].append(
            {
                "subject": subject,
                "native_class": int(cls),
                **{f: distribution(part[f].to_numpy(float)) for f in ["clifford_bas_sqi", "kurtosis_sqi"]},
            }
        )
    result["missingness"] = {}
    for label in FAMILIES:
        result["missingness"][label] = []
        for (subject, cls, pattern), part in frame.groupby(
            ["subject_id", "quality_class", f"pattern_{label}"]
        ):
            result["missingness"][label].append(
                {
                    "subject": subject,
                    "native_class": int(cls),
                    "pattern": pattern,
                    "count": len(part),
                    **metric(part, label),
                }
            )
    result["coefficient_stability_B"] = {}
    for j, name in enumerate(result["protocol"]["expanded_feature_order"]["B"]):
        values = [
            fold["models"]["B"]["coefficients"][j]
            for fold in folds
            if fold["models"]["B"]["status"] == "fit_complete"
        ]
        signs = np.sign(values).astype(int)
        nonzero = signs[signs != 0]
        result["coefficient_stability_B"][name] = {
            "values": values,
            "signs": signs,
            "median": np.median(values),
            "min": min(values),
            "max": max(values),
            "positive_folds": int((signs > 0).sum()),
            "negative_folds": int((signs < 0).sum()),
            "zero_folds": int((signs == 0).sum()),
            "both_signs": bool((signs > 0).any() and (signs < 0).any()),
            "ordered_nonzero_sign_flips": int((nonzero[1:] != nonzero[:-1]).sum()),
        }
    result["descriptive_correlations"] = {}
    for scope in ["all_development", *DEVELOPMENT]:
        part = frame if scope == "all_development" else frame[frame.subject_id.ne(scope)]
        result["descriptive_correlations"][scope] = {}
        for name in ["baseline_wander_ratio", *FEATURES]:
            pair = part[["clifford_bas_sqi", name]].dropna()
            result["descriptive_correlations"][scope][name] = {
                "n_pairs": len(pair),
                "pearson_r": pair.corr().iloc[0, 1] if len(pair) > 1 else None,
            }
    columns = [
        "cache_row",
        "subject_id",
        "recording_id",
        "start_sample",
        "end_sample",
        "quality_class",
        "stage0_status",
        "stage0_reason",
        *FAMILIES["B"],
        "baseline_wander_ratio",
        "p_A",
        "status_A",
        "pattern_A",
        "p_B",
        "status_B",
        "pattern_B",
    ]
    result["oof_columns"] = columns
    result["oof_rows"] = frame[columns].values.tolist()
    for rel, digest in {**protected, **code}.items():
        assert sha256_file(ROOT / rel) == digest
    assert sha256_file(CACHE) == metadata["feature_file_sha256"]
    assert archive_stat == (archive_path.stat().st_size, archive_path.stat().st_mtime_ns)
    result["integrity"] = {
        "protected_and_code_hashes_unchanged": True,
        "four_frozen_hashes_unchanged": True,
        "cache_hash_unchanged": True,
        "archive_size_mtime_unchanged": True,
        "opened_waveform_subjects": sorted({c["subject"] for c in result["source_checks"]}),
        "validation_test_examples_parsed": 0,
        "external_examples_loaded": 0,
        "external_inference": 0,
        "final_models_exported": 0,
        "feature_searches": 0,
        "hyperparameter_searches": 0,
        "threshold_changes": 0,
        "calibrations": 0,
        "runtime_UI_changes": 0,
        "dataset_SQI_extractions": {"clifford_bas_sqi": len(frame), "all_existing_features_reused": True},
    }
    result["status"] = "complete_numeric_results_awaiting_interpretation"
    result["completed_utc"] = datetime.now(UTC).isoformat()
    result["elapsed_seconds"] = time.monotonic() - started
    save(result)
    print(json.dumps(clean({k: result[k] for k in ["fits_run", "pooled", "macro"]}), indent=2), flush=True)


if __name__ == "__main__":
    run()
