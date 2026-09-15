"""Read-only, independent checks of the frozen Challenge 2017 research run."""

import json
from collections import Counter
from datetime import UTC, datetime

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score, confusion_matrix, log_loss, roc_auc_score

from app.quality.features import FEATURE_NAMES
from research.challenge2017_data import EXPECTED_LABELS, RECORD_FEATURES, read_reference
from research.prepare_butqdb import sha256_file, write_json_new
from research.run_challenge2017_noise import (
    BASE,
    FEATURES,
    GROUPING_AMENDMENT,
    LABEL_AUDIT,
    META,
    MODEL,
    PREDICTIONS,
    PROTOCOL,
    REPORTS,
    ROOT,
    SELECTION,
    SPLIT_AUDIT,
    TEST,
    WINDOWS,
    assert_protected,
)


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-12, equal_nan=True)


def replay(rows, state, calibrated=True):
    values = rows[state["feature_list"]].to_numpy(float)
    missing = ~np.isfinite(values)
    expanded = np.concatenate(
        [np.where(missing, state["imputation_medians"], values), missing.astype(float)], axis=1
    )
    logits = ((expanded - state["means"]) / state["scales"]) @ np.array(state["coefficients"])
    logits += state["intercept"]
    if calibrated:
        logits = logits * state["calibration_coefficient"] + state["calibration_intercept"]
    return expit(logits)


def verify():
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    meta, label, protocol = load(META), load(LABEL_AUDIT), load(PROTOCOL)
    split, selection, model, report = load(SPLIT_AUDIT), load(SELECTION), load(MODEL), load(TEST)
    checks = []
    for path, key in (
        (FEATURES, "feature_file_sha256"),
        (WINDOWS, "window_file_sha256"),
        (LABEL_AUDIT, "label_audit_sha256"),
        (PROTOCOL, "protocol_sha256"),
    ):
        assert sha256_file(path) == meta[key]
    assert sha256_file(ROOT / "training2017.zip") == label["archive_sha256"]
    assert sha256_file(ROOT / "REFERENCE-v3.csv") == label["reference_sha256"]
    assert sha256_file(SELECTION) == report["selection_sha256"] == model["metadata"]["selection_sha256"]
    assert sha256_file(SPLIT_AUDIT) == selection["split_audit_sha256"]
    assert sha256_file(GROUPING_AMENDMENT) == selection["grouping_amendment_sha256"]
    assert sha256_file(PREDICTIONS) == report["test_predictions_sha256"]
    assert_protected(meta["protected_hashes"])
    checks.append(
        "Source, feature, protocol, label, split, frozen-selection and prediction hashes match; protected 2011/QDB artifacts and application sources unchanged."
    )

    frame = pd.read_csv(FEATURES).set_index("recording_id", drop=False)
    windows = pd.read_csv(WINDOWS)
    assert not frame.index.duplicated().any() and len(frame) == 8528
    duplicate_groups = [g.recording_id.tolist() for _, g in frame.groupby("waveform_sha256") if len(g) > 1]
    assert sorted(duplicate_groups) == sorted(meta["duplicate_waveform_groups"])
    assert (frame.groupby("waveform_sha256").original_label.nunique() == 1).all()
    assert frame.original_label.to_dict() == read_reference(ROOT / "REFERENCE-v3.csv")
    assert Counter(frame.original_label) == EXPECTED_LABELS
    assert np.array_equal(frame.noisy_target, (frame.original_label == "~").astype(int))
    assert {"noisy_target", "original_label"}.isdisjoint(windows.columns)
    assert set(windows.recording_id) == set(frame.index)
    checks.append(
        "Exactly 8528 unique recording IDs; v3 mapping and all four counts match; two matching-label waveform pairs audited; no window targets."
    )

    verified_windows = 0
    for rid, group in windows.groupby("recording_id", sort=False):
        row = frame.loc[rid]
        group = group.sort_values("start_sample")
        start, end = group.start_sample.to_numpy(), group.end_sample.to_numpy()
        assert start[0] == 0 and end[-1] == row.sample_count
        assert np.array_equal(start[1:], end[:-1])
        assert np.all(group.sampling_rate == row.sampling_rate)
        assert set(group.feature_version) == {row.feature_version}
        duration = (end - start) / row.sampling_rate
        assert np.all((duration >= 5) & (duration <= 10))
        assert len(group) == row.window_count
        verified_windows += len(group)
        # Recompute summaries directly from the stored window table, without
        # calling the feature preparation implementation.
        for name in FEATURE_NAMES:
            values = group[name].to_numpy(float)
            finite = values[np.isfinite(values)]
            if len(finite):
                summaries = [
                    np.median(finite),
                    finite.mean(),
                    finite.min(),
                    finite.max(),
                    np.quantile(finite, 0.1),
                    np.quantile(finite, 0.9),
                ]
            else:
                summaries = [np.nan] * 6
            summaries.append(1 - len(finite) / len(values))
            columns = [
                f"{name}_{suffix}"
                for suffix in ("median", "mean", "min", "max", "p10", "p90", "fraction_unavailable")
            ]
            close(row[columns].to_numpy(float), summaries)
    assert verified_windows == meta["windows"] == len(windows)
    checks.append(
        f"All {verified_windows} windows cover their recordings without gaps/overlap; all 91 recording summaries independently recomputed."
    )

    ids = {name: set(part["recordings"]) for name, part in split["partitions"].items()}
    assert not (
        ids["train"] & ids["validation"] or ids["train"] & ids["test"] or ids["validation"] & ids["test"]
    )
    assert set.union(*ids.values()) == set(frame.index)
    wave_groups = {name: set(frame.loc[sorted(records)].waveform_sha256) for name, records in ids.items()}
    assert not (
        wave_groups["train"] & wave_groups["validation"]
        or wave_groups["train"] & wave_groups["test"]
        or wave_groups["validation"] & wave_groups["test"]
    )
    for name, part in split["partitions"].items():
        rows = frame.loc[sorted(ids[name])]
        assert len(rows) == part["recording_count"]
        assert int(rows.noisy_target.sum()) == part["noisy"]
        assert Counter(rows.original_label) == part["original_label_counts"]
    held_counts = Counter()
    for fold in selection["details"]["cv_folds"]:
        a, b = set(fold["train_recordings"]), set(fold["held_recordings"])
        assert not a & b and a | b == ids["train"]
        assert not set(frame.loc[sorted(a)].waveform_sha256) & set(frame.loc[sorted(b)].waveform_sha256)
        assert len(a) == len(fold["train_recordings"]) and len(b) == len(fold["held_recordings"])
        held_counts.update(b)
    assert held_counts == Counter({rid: 1 for rid in ids["train"]})
    checks.append(
        "Train/validation/test disjoint and exhaustive by both recording ID and waveform hash; CV confined to training with zero waveform overlap and each training recording held out exactly once."
    )

    training = frame.loc[sorted(ids["train"])]
    state = selection["state"]
    assert all(model[key] == value for key, value in state.items())
    names = []
    for name in RECORD_FEATURES:
        values = training[name].to_numpy(float)
        finite = values[np.isfinite(values)]
        if len(finite) and (np.ptp(finite) > 0 or len(finite) < len(values)):
            names.append(name)
    assert names == state["feature_list"]
    values = training[names].to_numpy(float)
    missing = ~np.isfinite(values)
    medians = np.nanmedian(np.where(missing, np.nan, values), axis=0)
    expanded = np.column_stack([np.where(missing, medians, values), missing.astype(float)])
    scales = expanded.std(axis=0)
    scales[scales == 0] = 1
    close(medians, state["imputation_medians"])
    close(expanded.mean(axis=0), state["means"])
    close(scales, state["scales"])
    chosen = max(selection["details"]["cv_trials"], key=lambda r: r["mean_noisy_AUPRC"])["C"]
    assert chosen == selection["details"]["selected_C"] == model["metadata"]["C"]
    for target in (0, 1):
        close(
            len(training) / (2 * (training.noisy_target == target).sum()),
            selection["details"]["training_class_weights"][str(target)],
        )
    checks.append(
        "Frozen model equals selection state; retained columns, imputation, scaling and class weights reproduced from training rows only; C follows training CV objective."
    )

    validation = frame.loc[sorted(ids["validation"])]
    pval, yval = replay(validation, model), validation.noisy_target.to_numpy(int)
    candidates = []
    for threshold in np.unique(np.append(pval, 1.0)):
        recall = float(np.mean(pval[yval == 1] >= threshold))
        specificity = float(np.mean(pval[yval == 0] < threshold))
        if specificity >= protocol["minimum_validation_specificity"]:
            candidates.append((recall, specificity, float(threshold)))
    close(max(candidates)[2], state["decision_threshold"])
    assert protocol["minimum_validation_specificity"] == 0.95
    checks.append(
        "Independent validation probability replay reproduces predeclared maximum-recall threshold under the 95% specificity constraint; no refitting."
    )

    held = frame.loc[sorted(ids["test"])]
    y = held.noisy_target.to_numpy(int)
    p, raw = replay(held, model), replay(held, model, calibrated=False)
    predictions = pd.read_csv(PREDICTIONS).set_index("recording_id").loc[held.index]
    assert set(predictions.index) == ids["test"] and len(predictions) == len(held)
    close(p, predictions.noisy_probability)
    for name, threshold in (("default_0_5", 0.5), ("validation_selected", model["decision_threshold"])):
        m = report["threshold_metrics"][name]
        predicted = (p >= threshold).astype(int)
        matrix = confusion_matrix(y, predicted, labels=[0, 1])
        assert matrix.tolist() == m["confusion_matrix_rows_true_columns_predicted"]
        tn, fp, fn, tp = matrix.ravel()
        close(tp / (tp + fn), m["noisy_recall_sensitivity"])
        close(tn / (tn + fp), m["specificity"])
        close(tp / (tp + fp) if tp + fp else 0, m["noisy_precision"])
        close(2 * tp / (2 * tp + fp + fn), m["noisy_F1"])
        close((tp / (tp + fn) + tn / (tn + fp)) / 2, m["balanced_accuracy"])
        assert fn == m["false_negatives_noisy_missed"] and fp == m["false_positives_not_noisy_flagged"]
        for kind, mask in (
            ("false_negative_recordings", (y == 1) & (predicted == 0)),
            ("false_positive_recordings", (y == 0) & (predicted == 1)),
        ):
            assert held.index[mask].tolist() == report["error_recording_ids"][name][kind]
    for key, probabilities in (("calibration_before", raw), ("calibration_after", p)):
        metrics = report[key]
        close(np.mean((y - probabilities) ** 2), metrics["Brier_score"])
        close(roc_auc_score(y, probabilities), metrics["AUROC"])
        close(average_precision_score(y, probabilities), metrics["noisy_AUPRC_average_precision"])
        close(log_loss(y, probabilities, labels=[0, 1]), metrics["log_loss"])
        ece = 0
        for bucket in metrics["reliability_bins"]:
            mask = (probabilities >= bucket["lower"]) & (
                (probabilities < bucket["upper"]) if bucket["upper"] < 1 else (probabilities <= 1)
            )
            assert mask.sum() == bucket["count"]
            close(probabilities[mask].mean(), bucket["mean_noisy_probability"])
            close(y[mask].mean(), bucket["observed_noisy_fraction"])
            ece += mask.mean() * abs(probabilities[mask].mean() - y[mask].mean())
        close(ece, metrics["ECE_10_equal_width_probability_bins"])
    assert not report["deployment_enabled"] and not model["metadata"]["deployment_enabled"]
    checks.append(
        "Exported JSON independently reproduces held-out probabilities, both confusion matrices, requested metrics, calibration bins and all FP/FN IDs."
    )

    test_log = REPORTS / "challenge2017-backend-tests.log"
    result = {
        "status": "passed",
        "verified_at": datetime.now(UTC).isoformat(),
        "checks": checks,
        "recordings": len(frame),
        "windows": len(windows),
        "test_recordings": len(held),
        "fitted_recording_features": len(names),
        "logistic_input_columns_including_missing_indicators": len(state["coefficients"]),
        "protected_hashes_verified": meta["protected_hashes"],
        "model_sha256": sha256_file(MODEL),
        "test_report_sha256": sha256_file(TEST),
        "backend_test_log_sha256": sha256_file(test_log),
        "backend_test_result": test_log.read_text(encoding="utf-8").strip().splitlines()[-1],
        "research_source_hashes": {str(p): sha256_file(p) for p in sorted(BASE.glob("*challenge2017*.py"))},
        "scope": "Read-only reproduction of frozen artifacts; no retraining, threshold changes or test-driven selection.",
    }
    write_json_new(REPORTS / "challenge2017-noise-verification.json", result)
    print(
        json.dumps(
            {
                k: v
                for k, v in result.items()
                if not k.endswith("hashes") and k != "protected_hashes_verified"
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    verify()
