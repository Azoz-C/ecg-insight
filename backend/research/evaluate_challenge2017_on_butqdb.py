"""Frozen external cross-dataset proxy evaluation. Contains no fitting code.

From backend: .venv/Scripts/python -m research.evaluate_challenge2017_on_butqdb
--stage prepare, then --stage evaluate. All outputs are new research reports.
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, softmax
from sklearn.metrics import average_precision_score, roc_auc_score

from app.quality.features import FEATURE_NAMES
from research.challenge2017_data import RECORD_FEATURES, SUMMARIES, aggregate_windows
from research.prepare_butqdb import sha256_file, write_json_new

BASE = Path(__file__).resolve().parent
REPORTS = BASE / "reports"
MODELS = BASE / "models"
CHALLENGE = MODELS / "challenge2017-noise-sqi-v1.json"
QDB = MODELS / "butqdb-sqi-v2-research.json"
CHALLENGE2011 = MODELS / "challenge2011-sqi-v2-research.json"
QDB_FEATURES = MODELS / "butqdb-sqi-v2-research.features.csv"
QDB_META = QDB_FEATURES.with_suffix(".metadata.json")
QDB_PRED = REPORTS / "butqdb-sqi-v2-test-predictions.csv"
QDB_SPLIT = REPORTS / "butqdb-split-audit.json"
PROTOCOL = REPORTS / "challenge2017-on-butqdb-protocol.json"
EXTERNAL = REPORTS / "challenge2017-on-butqdb-external-test.json"
SEGMENT_PRED = REPORTS / "challenge2017-on-butqdb-segment-predictions.csv"
SEGMENT_FEATURES = REPORTS / "challenge2017-on-butqdb-segment-features.csv"
WINDOW_PRED = REPORTS / "challenge2017-on-butqdb-window-comparison.csv"
RUN_AUDIT = REPORTS / "challenge2017-on-butqdb-run-audit.csv"
RESCUE = REPORTS / "challenge2017-qdb-rescue-analysis.json"
COMBINATION = REPORTS / "challenge2017-qdb-combination-analysis.json"
SUBJECTS = {"104", "111", "115"}
KEY = ["subject_id", "recording_id", "start_sample", "end_sample"]
METRIC_LABEL = "cross-dataset proxy performance"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def require_new(paths):
    for path in paths:
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite: {path}")


def unchanged(hashes):
    for path, expected in hashes.items():
        require(sha256_file(path) == expected, f"Protected file changed: {path}")


def saved_transform(rows, state):
    """Exact exported ordering and preprocessing; never estimates statistics."""
    names = state["feature_list"]
    require(len(names) == len(set(names)), "Duplicate retained feature names.")
    require(set(names) <= set(rows.columns), "Cannot construct every retained feature.")
    n = len(names)
    medians, means, scales = (np.asarray(state[k], float) for k in ("imputation_medians", "means", "scales"))
    require(medians.shape == (n,) and means.shape == scales.shape == (2 * n,), "Bad frozen dimensions.")
    require(
        np.isfinite(np.r_[medians, means, scales]).all() and (scales > 0).all(), "Bad frozen preprocessing."
    )
    values = rows[names].to_numpy(float)
    missing = ~np.isfinite(values)
    expanded = np.column_stack([np.where(missing, medians, values), missing.astype(float)])
    return (expanded - means) / scales


def challenge_probability(rows, state):
    x = saved_transform(rows, state)
    coefficients = np.asarray(state["coefficients"], float)
    require(state["classes"] == [0, 1] and coefficients.shape == (x.shape[1],), "Bad Challenge model.")
    score = x @ coefficients + state["intercept"]
    p = expit(state["calibration_coefficient"] * score + state["calibration_intercept"])
    require(np.isfinite(p).all(), "Invalid frozen Challenge probabilities.")
    return p


def qdb_probability(rows, state):
    x = saved_transform(rows, state)
    coefficients = np.asarray(state["coefficients"], float)
    require(state["classes"] == [1, 2, 3] and coefficients.shape == (3, x.shape[1]), "Bad QDB model.")
    require(state["temperature"] > 0, "Bad frozen QDB temperature.")
    return softmax((x @ coefficients.T + state["intercepts"]) / state["temperature"], axis=1)


def load_qdb_test():
    split = read(QDB_SPLIT)
    require(set(split["partitions"]["test"]["subjects"]) == SUBJECTS, "Frozen QDB test subjects differ.")
    for part in ("train", "validation"):
        require(not SUBJECTS & set(split["partitions"][part]["subjects"]), "QDB split leakage.")
    rows = pd.read_csv(QDB_FEATURES, dtype={"subject_id": str, "recording_id": str})
    # Filter only by the original frozen test subjects; no new split or outcomes.
    held = rows.loc[rows.subject_id.isin(SUBJECTS)].sort_values(KEY).reset_index(drop=True)
    saved = (
        pd.read_csv(QDB_PRED, dtype={"subject_id": str, "recording_id": str})
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    require(not held.duplicated(KEY).any() and not saved.duplicated(KEY).any(), "Duplicate QDB window key.")
    require(
        len(held) == len(saved) == split["partitions"]["test"]["window_count"], "QDB test coverage mismatch."
    )
    for key in [*KEY, "quality_class", "sampling_rate", "feature_version", "dataset_source"]:
        require(held[key].tolist() == saved[key].tolist(), f"QDB saved prediction mismatch: {key}")
    require(set(held.quality_class) == {1, 2, 3}, "Unexpected QDB labels.")
    require(((held.end_sample - held.start_sample) == 10 * held.sampling_rate).all(), "Non-10-second input.")
    require((held.subject_id == held.recording_id.str[:3]).all(), "Subject-record mismatch.")
    held["qdb_predicted_class"] = saved.predicted_class.to_numpy(int)
    held["window_id"] = (
        held.recording_id + ":" + held.start_sample.astype(str) + ":" + held.end_sample.astype(str)
    )
    return held, saved


def prepare():
    require_new(
        [PROTOCOL, EXTERNAL, SEGMENT_PRED, SEGMENT_FEATURES, WINDOW_PRED, RUN_AUDIT, RESCUE, COMBINATION]
    )
    # Preserve all existing reports/models, plus existing research and application code.
    protected_paths = list(MODELS.glob("*")) + list(REPORTS.glob("*"))
    protected_paths += list((BASE.parent / "app").rglob("*.py"))
    protected_paths += [
        BASE / n
        for n in (
            "challenge2017_data.py",
            "challenge2017_model.py",
            "butqdb_model.py",
            "run_butqdb_pipeline.py",
            "run_challenge2017_noise.py",
        )
    ]
    hashes = {
        str(p): sha256_file(p)
        for p in protected_paths
        if p.is_file() and not p.name.startswith("challenge2017-on-butqdb-")
    }
    challenge, qdb, meta = read(CHALLENGE), read(QDB), read(QDB_META)
    verify_challenge, verify_qdb = (
        read(REPORTS / "challenge2017-noise-verification.json"),
        read(REPORTS / "butqdb-verification.json"),
    )
    require(
        sha256_file(CHALLENGE) == verify_challenge["model_sha256"],
        "Challenge model differs from frozen verified model.",
    )
    unchanged(verify_qdb["artifact_hashes"])
    require(
        sha256_file(CHALLENGE2011) == meta["protected_challenge_hashes"][str(CHALLENGE2011)],
        "2011 model changed.",
    )
    require(
        sha256_file(QDB_FEATURES) == meta["feature_file_sha256"] == qdb["metadata"]["feature_file_sha256"],
        "QDB features changed.",
    )
    require(
        sha256_file(REPORTS / "butqdb-label-audit.json") == meta["label_audit_sha256"],
        "QDB label audit changed.",
    )
    require(read(QDB_SPLIT) == qdb["metadata"]["split_audit"], "QDB split differs from frozen model.")
    require(
        read(REPORTS / "butqdb-sqi-v2-test.json")["split_audit"] == read(QDB_SPLIT),
        "QDB split/report mismatch.",
    )
    require(
        abs(challenge["decision_threshold"] - 0.0992734456) < 5e-11, "Frozen threshold differs from request."
    )
    held, saved = load_qdb_test()
    require(
        set(held.feature_version) == {challenge["feature_version"]} == {meta["feature_version"]},
        "SQI versions differ.",
    )
    require(set(FEATURE_NAMES) <= set(held.columns), "Required SQI source columns missing.")
    require(
        set(challenge["feature_list"]) <= set(RECORD_FEATURES), "Unrecognized retained aggregate feature."
    )
    require(
        not any(n.startswith("powerline_ratio_") for n in challenge["feature_list"]),
        "Mains configuration mismatch affects retained features.",
    )
    qc, cc = meta["quality_config"], challenge["metadata"]["quality_config"]
    require(
        {k: v for k, v in qc.items() if k != "powerline_frequency"}
        == {k: v for k, v in cc.items() if k != "powerline_frequency"},
        "SQI settings incompatible.",
    )
    replay_qdb = qdb_probability(held, qdb)
    saved_qdb = saved[[f"class_{c}_probability" for c in (1, 2, 3)]].to_numpy(float)
    qdb_error = float(np.max(np.abs(replay_qdb - saved_qdb)))
    require(qdb_error < 1e-13, "Frozen QDB probabilities cannot be reproduced.")
    require(
        np.array_equal(1 + replay_qdb.argmax(axis=1), saved.predicted_class),
        "Frozen QDB predictions cannot be reproduced.",
    )
    baseline = {
        "class_3_windows": int((held.quality_class == 3).sum()),
        "detected": int(((held.quality_class == 3) & (held.qdb_predicted_class == 3)).sum()),
        "missed": int(((held.quality_class == 3) & (held.qdb_predicted_class != 3)).sum()),
    }
    require(
        baseline == {"class_3_windows": 244, "detected": 13, "missed": 231},
        "Previous QDB failure counts differ.",
    )
    # Reproduce the Challenge export on its own frozen saved test predictions.
    cf_path = MODELS / "challenge2017-noise-sqi-v1.features.csv"
    require(
        sha256_file(cf_path) == challenge["metadata"]["feature_file_sha256"], "Challenge features changed."
    )
    cp_path = REPORTS / "challenge2017-noise-test-predictions.csv"
    require(
        sha256_file(cp_path) == read(REPORTS / "challenge2017-noise-test.json")["test_predictions_sha256"],
        "Challenge predictions changed.",
    )
    cp = pd.read_csv(cp_path).set_index("recording_id")
    cf = pd.read_csv(cf_path).set_index("recording_id").loc[cp.index]
    challenge_error = float(np.max(np.abs(challenge_probability(cf, challenge) - cp.noisy_probability)))
    require(challenge_error < 1e-13, "Challenge model cannot be faithfully reproduced.")
    mapping = []
    for name in challenge["feature_list"]:
        matches = [
            (base, suffix) for base in FEATURE_NAMES for suffix in SUMMARIES if name == f"{base}_{suffix}"
        ]
        require(len(matches) == 1, "Ambiguous aggregate mapping.")
        base, suffix = matches[0]
        mapping.append(
            {
                "model_feature": name,
                "QDB_source_SQI": base,
                "summary": suffix,
                "source_unavailable_test_windows": int((~np.isfinite(held[base])).sum()),
            }
        )
    protocol = {
        "created_before_external_inference": datetime.now(UTC).isoformat(),
        "purpose": METRIC_LABEL,
        "status": "frozen_evaluation_protocol",
        "test_subjects": sorted(SUBJECTS),
        "primary": "30-second, nonoverlapping triples of consecutive 10-second windows, same subject/recording/native class 1/2/3. Sort by time; start each homogeneous contiguous run at its first available window, take complete triples greedily, and leave final one/two windows unassessed. Gaps and class boundaries reset the run. No outcome-based alignment or overlapping alternatives.",
        "secondary": "OUT-OF-DOMAIN 10-SECOND STRESS TEST: aggregate each single window separately using the unchanged Challenge aggregation helper; no primary claim.",
        "proxy_target": {
            "positive": "BUT QDB Class 3",
            "negative": "BUT QDB Classes 1+2",
            "warning": "Related to but not equivalent to Challenge ~. Neither clinical validation nor direct target validation.",
        },
        "thresholds": {"default_0_5": 0.5, "frozen": challenge["decision_threshold"]},
        "displayed_frozen_threshold": 0.0992734456,
        "threshold_precision": "Use the full saved float; verify the rounded requested value produces identical external flags. No threshold search.",
        "aggregation": "Use existing challenge2017_data.aggregate_windows without modification: finite-value median/mean/min/max/linear p10/p90 and fraction unavailable, None if no available values.",
        "preprocessing": "Use exact saved order, medians, indicators, means, scales, coefficients/intercept and Challenge-only Platt sigmoid. No external imputation/scaling/calibration fitting; unavailable values are not replaced by zero.",
        "rescue_and_combination_unit": "Original QDB 10-second windows. A primary segment flag is a contextual flag for its three members, not a separately trained window prediction. QDB native argmax Class 3 is its positive flag. No segment voting rule is invented for QDB.",
        "coverage_policy": "Report covered-window comparison and all-test-window flag coverage separately. Outside an eligible segment, Challenge 30-second inference is unavailable (abstains), not a negative prediction. For full-population operational OR/AND/staged flag accounting only, an abstention supplies no additional flag. Rescue denominator remains all 231 QDB misses; also report covered-miss denominator. Expose uncovered cases in every contingency interpretation.",
        "rules": {
            "OR": "QDB predicts 3 OR Challenge flags noisy",
            "AND": "QDB predicts 3 AND Challenge flags noisy",
            "staged": "Preserve every native QDB class; add Severe-noise warning / requires review when QDB predicts 1/2 and Challenge flags noisy. Never relabel to Class 3.",
        },
        "uncertainty_policy": "Descriptive counts and probabilities; no independence-based significance tests or confidence intervals. Only three test subjects and all known Class-3 windows are from subject 111.",
        "feature_compatibility": {
            "status": "compatible_for_frozen_inference_with_domain_shift",
            "incompatible_retained_features": [],
            "retained_feature_count": len(mapping),
            "ordered_mapping": mapping,
            "indicator_order": "one indicator per retained feature, appended in the same order",
            "QDB_config": qc,
            "Challenge_config": cc,
            "mains_difference": "50 Hz versus unspecified affects only powerline_ratio in the unchanged extractor; no retained Challenge feature uses it",
            "sampling_rates": {"QDB": sorted(held.sampling_rate.unique().tolist()), "Challenge": [300]},
            "domain_caution": "Same feature definitions do not eliminate differences in devices, sampling, amplitudes, morphology, duration or label meaning.",
        },
        "frozen_reproduction": {
            "QDB_max_absolute_probability_error": qdb_error,
            "Challenge_max_absolute_probability_error": challenge_error,
            "QDB_native_predictions_exact": True,
            "QDB_baseline": baseline,
            "QDB_test_classes_by_subject": {s: native_counts(g) for s, g in held.groupby("subject_id")},
        },
        "model_hashes_before": {str(p): sha256_file(p) for p in (CHALLENGE, QDB, CHALLENGE2011)},
        "protected_hashes": hashes,
        "no_retraining_recalibration_threshold_changes_or_deployment": True,
    }
    unchanged(hashes)
    write_json_new(PROTOCOL, protocol)
    print(
        json.dumps(
            {
                "status": protocol["status"],
                "reproduction": protocol["frozen_reproduction"],
                "retained_features_compatible": len(mapping),
            },
            indent=2,
        ),
        flush=True,
    )


def native_counts(rows):
    return {str(c): int((rows.quality_class == c).sum()) for c in (1, 2, 3)}


def make_segments(rows):
    """Label-defined homogeneous runs; deterministic nonoverlapping triplets."""
    rows = rows.sort_values(KEY).reset_index(drop=True)
    require(not rows.duplicated(KEY).any(), "Duplicate windows cannot form unique segments.")
    require(set(rows.quality_class) <= {1, 2, 3}, "Class 0 or invalid class cannot be used.")
    runs, current = [], []
    for row in rows.to_dict("records"):
        require(row["end_sample"] - row["start_sample"] == 10 * row["sampling_rate"], "Non-10-second window.")
        if current:
            prior = current[-1]
            same_record = (row["subject_id"], row["recording_id"]) == (
                prior["subject_id"],
                prior["recording_id"],
            )
            if same_record and row["start_sample"] < prior["end_sample"]:
                raise ValueError("Overlapping input windows.")
            contiguous = (
                same_record
                and row["quality_class"] == prior["quality_class"]
                and row["start_sample"] == prior["end_sample"]
                and row["sampling_rate"] == prior["sampling_rate"]
            )
            if not contiguous:
                runs.append(current)
                current = []
        current.append(row)
    if current:
        runs.append(current)
    segments, audit = [], []
    for run in runs:
        count = len(run) // 3
        audit.append(
            {
                "subject_id": run[0]["subject_id"],
                "recording_id": run[0]["recording_id"],
                "quality_class": run[0]["quality_class"],
                "start_sample": run[0]["start_sample"],
                "end_sample": run[-1]["end_sample"],
                "window_count": len(run),
                "complete_segments": count,
                "leftover_windows": len(run) % 3,
            }
        )
        for start in range(0, count * 3, 3):
            segments.append(run[start : start + 3])
    return segments, pd.DataFrame(audit)


def aggregate_units(groups, prefix):
    aggregated = []
    for i, members in enumerate(groups, 1):
        first, last = members[0], members[-1]
        row = {
            "dataset_source": "BUT_QDB",
            "analysis": prefix,
            "unit_id": f"{prefix}:{first['recording_id']}:{first['start_sample']}:{last['end_sample']}",
            "subject_id": first["subject_id"],
            "recording_id": first["recording_id"],
            "start_sample": first["start_sample"],
            "end_sample": last["end_sample"],
            "sampling_rate": first["sampling_rate"],
            "duration_seconds": (last["end_sample"] - first["start_sample"]) / first["sampling_rate"],
            "quality_class": first["quality_class"],
            "proxy_target": int(first["quality_class"] == 3),
            "window_count": len(members),
            "member_window_ids": "|".join(m["window_id"] for m in members),
        }
        row.update(aggregate_windows(members))
        aggregated.append(row)
        if i % 1000 == 0:
            print(f"AGGREGATION {prefix} {i}/{len(groups)}", flush=True)
    return pd.DataFrame(aggregated)


def divide(numerator, denominator):
    return float(numerator / denominator) if denominator else None


def binary_metrics(y, flags):
    y, flags = np.asarray(y, bool), np.asarray(flags, bool)
    require(y.shape == flags.shape, "Metric arrays do not align.")
    tn, fp, fn, tp = (int(mask.sum()) for mask in ((~y & ~flags), (~y & flags), (y & ~flags), (y & flags)))
    recall, specificity = divide(tp, tp + fn), divide(tn, tn + fp)
    return {
        "metric_label": METRIC_LABEL,
        "count": len(y),
        "positive_class_3": tp + fn,
        "negative_classes_1_2": tn + fp,
        "class_order": ["Class 1+2", "Class 3"],
        "confusion_matrix_rows_true_columns_flagged": [[tn, fp], [fn, tp]],
        "class_3_recall": recall,
        "class_3_precision": divide(tp, tp + fp),
        "specificity": specificity,
        "F1": divide(2 * tp, 2 * tp + fp + fn),
        "balanced_accuracy": (recall + specificity) / 2
        if recall is not None and specificity is not None
        else None,
        "false_negatives": fn,
        "false_positives": fp,
        "flagged": tp + fp,
    }


def probability_metrics(y, p):
    y, p = np.asarray(y, int), np.asarray(p, float)
    valid = len(np.unique(y)) == 2
    bins = []
    for i in range(10):
        mask = (p >= i / 10) & ((p < (i + 1) / 10) if i < 9 else (p <= 1))
        if mask.any():
            bins.append(
                {
                    "lower": i / 10,
                    "upper": (i + 1) / 10,
                    "count": int(mask.sum()),
                    "mean_Challenge_noisy_probability": float(p[mask].mean()),
                    "observed_QDB_class_3_fraction": float(y[mask].mean()),
                }
            )
    return {
        "metric_label": METRIC_LABEL,
        "AUROC": float(roc_auc_score(y, p)) if valid else None,
        "class_3_AUPRC_average_precision": float(average_precision_score(y, p)) if valid else None,
        "class_3_prevalence": float(y.mean()) if len(y) else None,
        "descriptive_proxy_Brier": float(np.mean((y - p) ** 2)) if len(y) else None,
        "descriptive_proxy_reliability_bins": bins,
        "calibration_warning": "Challenge-only calibrated noisy probability compared descriptively with a different QDB proxy target; no external calibration fitted.",
    }


def distributions(rows):
    result = {}
    for c in (1, 2, 3):
        values = rows.loc[rows.quality_class == c, "challenge_noisy_probability"].to_numpy(float)
        result[str(c)] = {
            "count": len(values),
            "mean": float(values.mean()) if len(values) else None,
            "median": float(np.median(values)) if len(values) else None,
            **{
                f"p{q}": float(np.quantile(values, q / 100)) if len(values) else None
                for q in (10, 25, 75, 90)
            },
        }
    return result


def analyze_units(rows, thresholds):
    y, p = rows.proxy_target.to_numpy(int), rows.challenge_noisy_probability.to_numpy(float)
    result = {
        "metric_label": METRIC_LABEL,
        "unit_count": len(rows),
        "native_class_counts": native_counts(rows),
        "threshold_metrics": {
            name: {"threshold": threshold, **binary_metrics(y, p >= threshold)}
            for name, threshold in thresholds.items()
        },
        "probability_metrics": probability_metrics(y, p),
        "probability_distributions_by_native_class": distributions(rows),
    }
    result["pairwise_classes"] = {}
    for negative in (1, 2):
        mask = rows.quality_class.isin([negative, 3]).to_numpy()
        result["pairwise_classes"][f"class_{negative}_vs_3"] = {
            "negative_class": negative,
            "probability_metrics": probability_metrics(y[mask], p[mask]),
            "threshold_metrics": {
                name: binary_metrics(y[mask], p[mask] >= t) for name, t in thresholds.items()
            },
        }
    result["per_subject"] = {}
    for subject, group in rows.groupby("subject_id"):
        sy, sp = group.proxy_target.to_numpy(int), group.challenge_noisy_probability.to_numpy(float)
        result["per_subject"][subject] = {
            "unit_count": len(group),
            "native_class_counts": native_counts(group),
            "threshold_metrics": {name: binary_metrics(sy, sp >= t) for name, t in thresholds.items()},
            "probability_metrics": probability_metrics(sy, sp),
            "probability_distributions_by_native_class": distributions(group),
        }
    return result


def contingency(qdb, challenge):
    qdb, challenge = np.asarray(qdb, bool), np.asarray(challenge, bool)
    return {
        "both_detect": int((qdb & challenge).sum()),
        "QDB_only": int((qdb & ~challenge).sum()),
        "Challenge_only": int((~qdb & challenge).sum()),
        "neither_flag": int((~qdb & ~challenge).sum()),
    }


def interactions(rows, probabilities, thresholds, coverage):
    y = rows.quality_class.to_numpy(int) == 3
    qdb = rows.qdb_predicted_class.to_numpy(int) == 3
    coverage = np.asarray(coverage, bool)
    rescue, combination = {}, {}
    for name, threshold in thresholds.items():
        challenge = coverage & (probabilities >= threshold)
        missed = y & ~qdb
        covered_positive = y & coverage
        rescue[name] = {
            "threshold": threshold,
            "all_true_class_3_windows": int(y.sum()),
            "QDB_detected": int((y & qdb).sum()),
            "QDB_missed": int(missed.sum()),
            "covered_class_3_windows": int(covered_positive.sum()),
            "uncovered_class_3_windows": int((y & ~coverage).sum()),
            "covered_QDB_misses": int((missed & coverage).sum()),
            "uncovered_QDB_misses": int((missed & ~coverage).sum()),
            "challenge_rescue_count": int((missed & challenge).sum()),
            "challenge_rescue_rate_all_QDB_misses": divide((missed & challenge).sum(), missed.sum()),
            "challenge_rescue_rate_covered_QDB_misses": divide(
                (missed & challenge).sum(), (missed & coverage).sum()
            ),
            "covered_class_3_contingency": contingency(qdb[covered_positive], challenge[covered_positive]),
            "all_class_3_flag_contingency_uncovered_supplies_no_flag": contingency(qdb[y], challenge[y]),
            "rescued_window_ids": rows.loc[missed & challenge, "window_id"].tolist(),
            "covered_neither_window_ids": rows.loc[y & coverage & ~qdb & ~challenge, "window_id"].tolist(),
            "uncovered_missed_window_ids": rows.loc[missed & ~coverage, "window_id"].tolist(),
        }
        scopes = {}
        for scope, mask in (
            ("covered_windows", coverage),
            ("all_test_windows_uncovered_supplies_no_flag", np.ones(len(rows), bool)),
        ):
            staged = ~qdb & challenge
            metrics = {
                rule: binary_metrics(y[mask], flags[mask])
                for rule, flags in (
                    ("QDB_baseline", qdb),
                    ("Challenge_segment_flag", challenge),
                    ("OR", qdb | challenge),
                    ("AND", qdb & challenge),
                )
            }
            alarms = {}
            for c in (1, 2):
                subset = mask & (rows.quality_class.to_numpy(int) == c)
                alarms[str(c)] = {
                    "windows": int(subset.sum()),
                    **{
                        rule: {
                            "count": int((subset & flags).sum()),
                            "rate": divide((subset & flags).sum(), subset.sum()),
                        }
                        for rule, flags in (
                            ("QDB", qdb),
                            ("Challenge", challenge),
                            ("either", qdb | challenge),
                            ("both", qdb & challenge),
                            ("new_staged_warning", staged),
                        )
                    },
                }
            scopes[scope] = {
                "window_count": int(mask.sum()),
                "rule_metrics": metrics,
                "false_positive_interaction_by_native_class": alarms,
                "staged_rule": {
                    "native_QDB_predictions_preserved": True,
                    "automatically_reclassified_as_Class_3": 0,
                    "new_warning_count": int((mask & staged).sum()),
                    "new_warning_by_true_native_class": {
                        str(c): int((mask & staged & (rows.quality_class.to_numpy(int) == c)).sum())
                        for c in (1, 2, 3)
                    },
                    "new_warning_by_QDB_predicted_class": {
                        str(c): int((mask & staged & (rows.qdb_predicted_class.to_numpy(int) == c)).sum())
                        for c in (1, 2)
                    },
                    "warning_text": "Severe-noise warning / requires review",
                    "existing_Class_3_flag_or_review_warning_metrics": metrics["OR"],
                },
            }
        combination[name] = scopes
    return rescue, combination


def evaluate():
    outputs = [EXTERNAL, SEGMENT_PRED, SEGMENT_FEATURES, WINDOW_PRED, RUN_AUDIT, RESCUE, COMBINATION]
    require_new(outputs)
    protocol = read(PROTOCOL)
    unchanged(protocol["protected_hashes"])
    rows, _ = load_qdb_test()
    challenge = read(CHALLENGE)
    thresholds = protocol["thresholds"]
    require(thresholds["frozen"] == challenge["decision_threshold"], "Protocol threshold changed.")
    groups, run_audit = make_segments(rows)
    require(len(groups) > 0, "No eligible 30-second segments.")
    print(f"PRIMARY_SEGMENTS {len(groups)}; windows covered {3 * len(groups)}/{len(rows)}", flush=True)
    segments = aggregate_units(groups, "primary_30s")
    segments["challenge_noisy_probability"] = challenge_probability(segments, challenge)
    stress = aggregate_units([[row] for row in rows.to_dict("records")], "stress_10s")
    stress["challenge_noisy_probability"] = challenge_probability(stress, challenge)
    for frame in (segments, stress):
        for name, threshold in thresholds.items():
            frame[f"challenge_flag_{name}"] = (frame.challenge_noisy_probability >= threshold).astype(int)
        require(
            np.array_equal(
                frame.challenge_noisy_probability >= thresholds["frozen"],
                frame.challenge_noisy_probability >= protocol["displayed_frozen_threshold"],
            ),
            "Rounded and exact threshold differ on external flags; report precision discrepancy before continuing.",
        )
    window_map = {}
    for segment in segments.to_dict("records"):
        for wid in segment["member_window_ids"].split("|"):
            require(wid not in window_map, "Overlapping primary segments.")
            window_map[wid] = segment
    windows = rows[
        ["dataset_source", *KEY, "window_id", "sampling_rate", "quality_class", "qdb_predicted_class"]
    ].copy()
    windows["primary_segment_id"] = windows.window_id.map({k: v["unit_id"] for k, v in window_map.items()})
    windows["primary_covered"] = windows.primary_segment_id.notna()
    windows["challenge_30s_context_probability"] = windows.window_id.map(
        {k: v["challenge_noisy_probability"] for k, v in window_map.items()}
    )
    require(
        stress.member_window_ids.tolist() == windows.window_id.tolist(),
        "Stress-test window alignment failed.",
    )
    windows["challenge_10s_stress_probability"] = stress.challenge_noisy_probability.to_numpy()
    for name, threshold in thresholds.items():
        windows[f"challenge_30s_context_flag_{name}"] = (
            (windows.challenge_30s_context_probability >= threshold)
            .astype(float)
            .where(windows.primary_covered)
        )
        windows[f"challenge_10s_stress_flag_{name}"] = (
            windows.challenge_10s_stress_probability >= threshold
        ).astype(int)
    primary_rescue, primary_rules = interactions(
        rows, windows.challenge_30s_context_probability.to_numpy(float), thresholds, windows.primary_covered
    )
    stress_rescue, stress_rules = interactions(
        rows, windows.challenge_10s_stress_probability.to_numpy(float), thresholds, np.ones(len(rows), bool)
    )
    coverage = {
        "eligible_segments": len(segments),
        "covered_windows": int(windows.primary_covered.sum()),
        "uncovered_windows": int((~windows.primary_covered).sum()),
        "coverage_fraction": float(windows.primary_covered.mean()),
        "homogeneous_runs": len(run_audit),
        "leftover_policy": "Final one/two windows of each homogeneous run excluded from primary; retained in secondary stress test. No score-based exclusions.",
        "by_native_class": {},
        "by_subject": {},
    }
    for c in (1, 2, 3):
        mask = windows.quality_class == c
        coverage["by_native_class"][str(c)] = {
            "segments": int((segments.quality_class == c).sum()),
            "test_windows": int(mask.sum()),
            "covered_windows": int((mask & windows.primary_covered).sum()),
            "uncovered_windows": int((mask & ~windows.primary_covered).sum()),
        }
    for subject in sorted(SUBJECTS):
        group = windows[windows.subject_id == subject]
        coverage["by_subject"][subject] = {
            "windows": len(group),
            "native_class_counts": native_counts(group),
            "covered_windows": int(group.primary_covered.sum()),
            "uncovered_windows": int((~group.primary_covered).sum()),
        }
    source_columns = [
        "dataset_source",
        "analysis",
        "unit_id",
        "subject_id",
        "recording_id",
        "start_sample",
        "end_sample",
        "sampling_rate",
        "duration_seconds",
        "quality_class",
        "proxy_target",
        "window_count",
        "member_window_ids",
    ]
    limitations = [
        "All metrics are cross-dataset proxy performance. Challenge ~ and QDB Class 3 are related but not equivalent; this is neither clinical validation nor direct target validation.",
        "Only three held-out QDB subjects; every true Class-3 example belongs to subject 111. Correlated segments/windows cannot supply independent severe-noise subjects.",
        "Primary segments use ground-truth homogeneous class runs, exclude short remnants/transitions and are a conditional diagnostic experiment. Such class boundaries are not known in deployment.",
        "Primary interactions count original windows covered by flagged segments, not independent window-level Challenge predictions. Each segment can contribute three correlated window exposures.",
        "Primary-uncovered windows receive no Challenge inference. Full-window flag accounting treats this as no added flag, not evidence of a negative model prediction; covered-only results are also supplied.",
        "The secondary 10-second stress analysis collapses median/mean/min/max/quantiles to one available value, with unavailable fractions 0 or 1, and cannot replace the primary length-matched result.",
        "Sampling and acquisition domains differ (QDB 1000 Hz; Challenge 300 Hz). Existing SQIs were reused unchanged, with no resampling, signal extraction changes or external normalization.",
        "Probabilities retain Challenge-only calibration; descriptive Brier/reliability comparisons with the QDB proxy target do not establish externally calibrated risk.",
        "OR/AND/staged simulations are fixed descriptive rules, not fitted ensemble models. Staged warnings preserve native QDB labels and need prospective evaluation before use.",
        "No retraining, recalibration, threshold search, dataset merging, model modification, website change or deployment occurred.",
    ]
    result = {
        "status": "completed",
        "metric_label": METRIC_LABEL,
        "protocol_path": str(PROTOCOL),
        "protocol_sha256": sha256_file(PROTOCOL),
        "frozen_reproduction": protocol["frozen_reproduction"],
        "feature_compatibility": protocol["feature_compatibility"],
        "thresholds": thresholds,
        "rounded_threshold_flags_identical": True,
        "coverage": coverage,
        "primary_30_second_segments": analyze_units(segments, thresholds),
        "secondary_out_of_domain_10_second_stress_test": analyze_units(stress, thresholds),
        "limitations": limitations,
        "model_hashes_before": protocol["model_hashes_before"],
        "model_hashes_after": {str(p): sha256_file(p) for p in (CHALLENGE, QDB, CHALLENGE2011)},
        "protected_existing_files_unchanged": True,
        "no_model_changes": True,
        "deployment_enabled": False,
    }
    result["feature_compatibility"]["external_unavailable_retained_aggregate_counts"] = {
        "primary_30s": {n: int((~np.isfinite(segments[n])).sum()) for n in challenge["feature_list"]},
        "stress_10s": {n: int((~np.isfinite(stress[n])).sum()) for n in challenge["feature_list"]},
    }
    rescue_report = {
        "metric_label": METRIC_LABEL,
        "unit": protocol["rescue_and_combination_unit"],
        "coverage_policy": protocol["coverage_policy"],
        "primary_30s_context": primary_rescue,
        "secondary_10s_stress": stress_rescue,
    }
    combination_report = {
        "metric_label": METRIC_LABEL,
        "unit": protocol["rescue_and_combination_unit"],
        "coverage_policy": protocol["coverage_policy"],
        "rules": protocol["rules"],
        "primary_30s_context": primary_rules,
        "secondary_10s_stress": stress_rules,
    }
    unchanged(protocol["protected_hashes"])
    require(result["model_hashes_before"] == result["model_hashes_after"], "Model hashes changed.")
    segments[source_columns + RECORD_FEATURES].to_csv(SEGMENT_FEATURES, index=False, mode="x")
    segments[
        source_columns
        + ["challenge_noisy_probability", "challenge_flag_default_0_5", "challenge_flag_frozen"]
    ].to_csv(SEGMENT_PRED, index=False, mode="x")
    windows.to_csv(WINDOW_PRED, index=False, mode="x")
    run_audit.to_csv(RUN_AUDIT, index=False, mode="x")
    write_json_new(RESCUE, rescue_report)
    write_json_new(COMBINATION, combination_report)
    result["evaluation_artifact_sha256"] = {str(p): sha256_file(p) for p in outputs if p != EXTERNAL}
    write_json_new(EXTERNAL, result)
    print(
        json.dumps(
            {
                "primary": result["primary_30_second_segments"]["threshold_metrics"],
                "primary_probability_metrics": {
                    k: v
                    for k, v in result["primary_30_second_segments"]["probability_metrics"].items()
                    if k != "descriptive_proxy_reliability_bins"
                },
                "rescue": {
                    name: {k: v for k, v in data.items() if not k.endswith("window_ids")}
                    for name, data in primary_rescue.items()
                },
                "coverage": coverage,
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["prepare", "evaluate", "all"], default="all")
    args = parser.parse_args()
    if args.stage in ("prepare", "all"):
        prepare()
    if args.stage in ("evaluate", "all"):
        evaluate()
