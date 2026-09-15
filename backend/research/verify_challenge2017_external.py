"""Independent read-only checks of frozen external proxy results and accounting."""

import json
from datetime import UTC, datetime

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score

from research.evaluate_challenge2017_on_butqdb import (
    BASE,
    CHALLENGE,
    COMBINATION,
    EXTERNAL,
    KEY,
    PROTOCOL,
    QDB_FEATURES,
    QDB_PRED,
    REPORTS,
    RESCUE,
    RUN_AUDIT,
    SEGMENT_FEATURES,
    SEGMENT_PRED,
    SUBJECTS,
    WINDOW_PRED,
    read,
    unchanged,
)
from research.prepare_butqdb import sha256_file, write_json_new


def close(a, b):
    np.testing.assert_allclose(a, b, rtol=1e-10, atol=1e-12, equal_nan=True)


def manual_probability(frame, model):
    x = frame[model["feature_list"]].to_numpy(float)
    missing = ~np.isfinite(x)
    x = np.concatenate([np.where(missing, model["imputation_medians"], x), missing * 1.0], axis=1)
    x = (x - np.array(model["means"])) / np.array(model["scales"])
    z = x.dot(np.array(model["coefficients"])) + model["intercept"]
    return expit(z * model["calibration_coefficient"] + model["calibration_intercept"])


def verify_binary(saved, y, flags):
    matrix = confusion_matrix(y, flags, labels=[0, 1])
    assert matrix.tolist() == saved["confusion_matrix_rows_true_columns_flagged"]
    tn, fp, fn, tp = matrix.ravel()
    assert saved["count"] == len(y) and saved["false_negatives"] == fn and saved["false_positives"] == fp
    ratio = lambda a, b: float(a / b) if b else None
    sensitivity, specificity = ratio(tp, tp + fn), ratio(tn, tn + fp)
    values = {
        "class_3_recall": sensitivity,
        "specificity": specificity,
        "class_3_precision": ratio(tp, tp + fp),
        "F1": ratio(2 * tp, 2 * tp + fp + fn),
        "balanced_accuracy": (sensitivity + specificity) / 2
        if sensitivity is not None and specificity is not None
        else None,
    }
    for key, value in values.items():
        if value is None:
            assert saved[key] is None
        else:
            close(saved[key], value)


def verify_probabilities(saved, y, p):
    if len(np.unique(y)) == 2:
        close(saved["AUROC"], roc_auc_score(y, p))
        close(saved["class_3_AUPRC_average_precision"], average_precision_score(y, p))
    else:
        assert saved["AUROC"] is None and saved["class_3_AUPRC_average_precision"] is None
    close(saved["descriptive_proxy_Brier"], np.mean((y - p) ** 2))
    for bucket in saved["descriptive_proxy_reliability_bins"]:
        mask = (p >= bucket["lower"]) & ((p < bucket["upper"]) if bucket["upper"] < 1 else (p <= 1))
        assert bucket["count"] == mask.sum()
        close(bucket["mean_Challenge_noisy_probability"], p[mask].mean())
        close(bucket["observed_QDB_class_3_fraction"], y[mask].mean())


def verify_analysis(saved, frame, p, thresholds):
    native = frame.quality_class.to_numpy(int)
    y = (native == 3).astype(int)
    assert saved["unit_count"] == len(frame)
    assert saved["native_class_counts"] == {str(c): int((native == c).sum()) for c in (1, 2, 3)}
    for name, threshold in thresholds.items():
        verify_binary(saved["threshold_metrics"][name], y, p >= threshold)
    verify_probabilities(saved["probability_metrics"], y, p)
    for c in (1, 2, 3):
        values = p[native == c]
        d = saved["probability_distributions_by_native_class"][str(c)]
        assert d["count"] == len(values)
        close(d["mean"], values.mean())
        close(d["median"], np.median(values))
        for q in (10, 25, 75, 90):
            close(d[f"p{q}"], np.quantile(values, q / 100))
    for c in (1, 2):
        mask = (native == c) | (native == 3)
        pair = saved["pairwise_classes"][f"class_{c}_vs_3"]
        verify_probabilities(pair["probability_metrics"], y[mask], p[mask])
        for name, threshold in thresholds.items():
            verify_binary(pair["threshold_metrics"][name], y[mask], p[mask] >= threshold)
    for subject, data in saved["per_subject"].items():
        mask = (frame.subject_id == subject).to_numpy()
        assert data["unit_count"] == mask.sum()
        assert data["native_class_counts"] == {str(c): int(((native == c) & mask).sum()) for c in (1, 2, 3)}
        verify_probabilities(data["probability_metrics"], y[mask], p[mask])
        for name, threshold in thresholds.items():
            verify_binary(data["threshold_metrics"][name], y[mask], p[mask] >= threshold)


def verify():
    protocol, result, model = read(PROTOCOL), read(EXTERNAL), read(CHALLENGE)
    unchanged(protocol["protected_hashes"])
    unchanged(result["evaluation_artifact_sha256"])
    assert result["model_hashes_before"] == result["model_hashes_after"] == protocol["model_hashes_before"]
    assert sha256_file(PROTOCOL) == result["protocol_sha256"]
    dtype = {"subject_id": str, "recording_id": str}
    source = pd.read_csv(QDB_FEATURES, dtype=dtype)
    source = source[source.subject_id.isin(SUBJECTS)].sort_values(KEY).reset_index(drop=True)
    saved_qdb = pd.read_csv(QDB_PRED, dtype=dtype).sort_values(KEY).reset_index(drop=True)
    windows = pd.read_csv(WINDOW_PRED, dtype=dtype)
    segments = pd.read_csv(SEGMENT_PRED, dtype=dtype)
    features = pd.read_csv(SEGMENT_FEATURES, dtype=dtype)
    assert source[KEY].equals(windows[KEY]) and source[KEY].equals(saved_qdb[KEY])
    assert windows.qdb_predicted_class.tolist() == saved_qdb.predicted_class.tolist()
    assert set(windows.subject_id) == SUBJECTS
    assert len(windows) == 7898 and (windows.quality_class == 3).sum() == 244
    assert set(windows.loc[windows.quality_class == 3, "subject_id"]) == {"111"}
    checks = [
        "Frozen model hashes and all protected pre-existing artifacts unchanged; test subjects and QDB prediction identities match exactly."
    ]

    # Independently form run boundaries using shifted columns, then enumerate triples.
    breaks = (
        (source.subject_id != source.subject_id.shift())
        | (source.recording_id != source.recording_id.shift())
        | (source.quality_class != source.quality_class.shift())
        | (source.start_sample != source.end_sample.shift())
        | (source.sampling_rate != source.sampling_rate.shift())
    )
    group_ids = breaks.cumsum()
    expected_groups = []
    lengths = []
    for _, run in source.groupby(group_ids):
        lengths.append(len(run))
        for start in range(0, len(run) - 2, 3):
            expected_groups.append(run.iloc[start : start + 3])
    assert len(expected_groups) == len(segments) == len(features)
    audit = pd.read_csv(RUN_AUDIT)
    assert audit.window_count.tolist() == lengths
    assert audit.leftover_windows.sum() == len(source) - len(segments) * 3
    assigned = set()
    for i, group in enumerate(expected_groups):
        saved = segments.iloc[i]
        frow = features.iloc[i]
        assert (
            group.subject_id.nunique() == group.recording_id.nunique() == group.quality_class.nunique() == 1
        )
        assert group.start_sample.iloc[1:].tolist() == group.end_sample.iloc[:-1].tolist()
        assert (
            saved.start_sample == group.start_sample.iloc[0] and saved.end_sample == group.end_sample.iloc[-1]
        )
        assert saved.duration_seconds == 30 and saved.window_count == 3
        ids = [f"{r.recording_id}:{r.start_sample}:{r.end_sample}" for r in group.itertuples()]
        assert "|".join(ids) == saved.member_window_ids
        assert not assigned & set(ids)
        assigned.update(ids)
        # Verify each retained aggregate directly from the three source rows.
        for entry in protocol["feature_compatibility"]["ordered_mapping"]:
            values = group[entry["QDB_source_SQI"]].to_numpy(float)
            valid = values[np.isfinite(values)]
            suffix = entry["summary"]
            if suffix == "fraction_unavailable":
                expected = 1 - len(valid) / 3
            elif not len(valid):
                expected = np.nan
            elif suffix == "median":
                expected = np.median(valid)
            elif suffix == "mean":
                expected = valid.mean()
            elif suffix == "min":
                expected = valid.min()
            elif suffix == "max":
                expected = valid.max()
            else:
                expected = np.quantile(valid, int(suffix[1:]) / 100)
            close(frow[entry["model_feature"]], expected)
    assert assigned == set(windows.loc[windows.primary_covered, "window_id"])
    assert windows.loc[~windows.primary_covered, "challenge_30s_context_probability"].isna().all()
    checks.append(
        "Every primary segment independently reconstructed: same subject/record/class, consecutive, exactly 30 seconds, zero overlap; all retained aggregates and excluded remnants match."
    )

    pseg = manual_probability(features, model)
    close(pseg, segments.challenge_noisy_probability)
    segment_map = dict(zip(segments.unit_id, pseg, strict=True))
    mapped = windows.primary_segment_id.map(segment_map).to_numpy(float)
    close(mapped, windows.challenge_30s_context_probability)
    single = {}
    for entry in protocol["feature_compatibility"]["ordered_mapping"]:
        values = source[entry["QDB_source_SQI"]].to_numpy(float)
        single[entry["model_feature"]] = (
            (~np.isfinite(values)).astype(float) if entry["summary"] == "fraction_unavailable" else values
        )
    pstress = manual_probability(pd.DataFrame(single), model)
    close(pstress, windows.challenge_10s_stress_probability)
    thresholds = protocol["thresholds"]
    for name, threshold in thresholds.items():
        assert np.array_equal(pseg >= threshold, segments[f"challenge_flag_{name}"])
        assert np.array_equal(pstress >= threshold, windows[f"challenge_10s_stress_flag_{name}"])
    verify_analysis(result["primary_30_second_segments"], segments, pseg, thresholds)
    verify_analysis(result["secondary_out_of_domain_10_second_stress_test"], windows, pstress, thresholds)
    checks.append(
        "Independent frozen preprocessing, coefficient and Platt replay reproduce all primary and stress probabilities; both thresholds, aggregate/pairwise/subject metrics and distributions match."
    )

    native = windows.quality_class.to_numpy(int)
    y = native == 3
    q = windows.qdb_predicted_class.to_numpy(int) == 3
    rescue, combinations = read(RESCUE), read(COMBINATION)
    for analysis, probabilities, covered in (
        ("primary_30s_context", mapped, windows.primary_covered.to_numpy(bool)),
        ("secondary_10s_stress", pstress, np.ones(len(windows), bool)),
    ):
        for name, threshold in thresholds.items():
            c = covered & (probabilities >= threshold)
            missed = y & ~q
            r = rescue[analysis][name]
            assert r["challenge_rescue_count"] == (missed & c).sum()
            close(r["challenge_rescue_rate_all_QDB_misses"], (missed & c).sum() / 231)
            assert r["uncovered_QDB_misses"] == (missed & ~covered).sum()
            assert set(r["rescued_window_ids"]) == set(windows.loc[missed & c, "window_id"])
            for key, mask in (
                ("covered_class_3_contingency", y & covered),
                ("all_class_3_flag_contingency_uncovered_supplies_no_flag", y),
            ):
                expected = {
                    "both_detect": int((mask & q & c).sum()),
                    "QDB_only": int((mask & q & ~c).sum()),
                    "Challenge_only": int((mask & ~q & c).sum()),
                    "neither_flag": int((mask & ~q & ~c).sum()),
                }
                assert r[key] == expected
            for scope, mask in (
                ("covered_windows", covered),
                ("all_test_windows_uncovered_supplies_no_flag", np.ones(len(windows), bool)),
            ):
                d = combinations[analysis][name][scope]
                for rule, flags in (
                    ("QDB_baseline", q),
                    ("Challenge_segment_flag", c),
                    ("OR", q | c),
                    ("AND", q & c),
                ):
                    verify_binary(d["rule_metrics"][rule], y[mask], flags[mask])
                for label in (1, 2):
                    subset = mask & (native == label)
                    alarms = d["false_positive_interaction_by_native_class"][str(label)]
                    assert alarms["windows"] == subset.sum()
                    for rule, flags in (
                        ("QDB", q),
                        ("Challenge", c),
                        ("either", q | c),
                        ("both", q & c),
                        ("new_staged_warning", ~q & c),
                    ):
                        assert alarms[rule]["count"] == (subset & flags).sum()
                        close(alarms[rule]["rate"], (subset & flags).sum() / subset.sum())
                stage = d["staged_rule"]
                assert (
                    stage["native_QDB_predictions_preserved"]
                    and stage["automatically_reclassified_as_Class_3"] == 0
                )
                assert stage["new_warning_count"] == (mask & ~q & c).sum()
                assert stage["new_warning_by_true_native_class"] == {
                    str(label): int((mask & ~q & c & (native == label)).sum()) for label in (1, 2, 3)
                }
    checks.append(
        "Rescue count/231 denominator, covered and uncovered contingencies, Class-1/2 false-alarm interactions, OR/AND rules and non-relabeling staged warnings independently checked at both thresholds and analysis lengths."
    )
    unchanged(protocol["protected_hashes"])
    log = REPORTS / "challenge2017-on-butqdb-backend-tests.log"
    output = {
        "status": "passed",
        "verified_at": datetime.now(UTC).isoformat(),
        "checks": checks,
        "model_hashes_before_and_after": protocol["model_hashes_before"],
        "backend_test_result": log.read_text().strip().splitlines()[-1],
        "backend_test_log_sha256": sha256_file(log),
        "external_report_sha256": sha256_file(EXTERNAL),
        "source_hashes": {
            str(p): sha256_file(p)
            for p in (BASE / "evaluate_challenge2017_on_butqdb.py", BASE / "verify_challenge2017_external.py")
        },
        "no_fitting_or_model_modification": True,
    }
    write_json_new(REPORTS / "challenge2017-on-butqdb-verification.json", output)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    verify()
