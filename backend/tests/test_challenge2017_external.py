"""Contracts for a frozen external evaluation; no model fitting or signal extraction."""

import json

import numpy as np
import pandas as pd
import pytest

from app.quality.features import FEATURE_NAMES
from research.evaluate_challenge2017_on_butqdb import (
    aggregate_units,
    binary_metrics,
    challenge_probability,
    interactions,
    make_segments,
    probability_metrics,
    saved_transform,
)


def rows_for_classes(classes, subject="111", recording="111001"):
    rows = []
    for i, label in enumerate(classes):
        row = {
            "subject_id": subject,
            "recording_id": recording,
            "start_sample": i * 10000,
            "end_sample": (i + 1) * 10000,
            "sampling_rate": 1000,
            "quality_class": label,
            "window_id": f"{recording}:{i * 10000}:{(i + 1) * 10000}",
        }
        row.update({name: np.nan for name in FEATURE_NAMES})
        row["spectral_sqi"] = i / 10
        rows.append(row)
    return pd.DataFrame(rows)


def test_primary_segments_do_not_overlap_or_cross_native_class_boundaries():
    rows = rows_for_classes([1] * 7 + [2] * 5 + [3] * 2)
    groups, audit = make_segments(rows)
    assert len(groups) == 3 and audit.leftover_windows.sum() == 5
    assert [g[0]["quality_class"] for g in groups] == [1, 1, 2]
    members = [row["window_id"] for g in groups for row in g]
    assert len(members) == len(set(members)) == 9
    assert all(len({row["quality_class"] for row in g}) == 1 for g in groups)


def test_gaps_subjects_and_recordings_break_runs():
    rows = rows_for_classes([3] * 4)
    rows.loc[2:, ["start_sample", "end_sample"]] += 10000
    groups, audit = make_segments(rows)
    assert groups == [] and audit.window_count.tolist() == [2, 2]
    rows = pd.concat([rows_for_classes([3, 3]), rows_for_classes([3, 3], "104", "104001")])
    assert make_segments(rows)[0] == []


@pytest.mark.parametrize("defect", ["duplicate", "overlap", "class0", "short"])
def test_invalid_window_geometry_or_labels_are_rejected(defect):
    rows = rows_for_classes([1] * 3)
    if defect == "duplicate":
        rows = pd.concat([rows, rows.iloc[:1]])
    elif defect == "overlap":
        rows.loc[1, ["start_sample", "end_sample"]] -= 1
    elif defect == "class0":
        rows.loc[1, "quality_class"] = 0
    else:
        rows.loc[1, "end_sample"] -= 1
    with pytest.raises(ValueError):
        make_segments(rows)


def test_aggregation_reuses_finite_values_and_preserves_all_missing_features():
    rows = rows_for_classes([3, 3, 3])
    rows.loc[0, "spectral_sqi"] = np.nan
    aggregate = aggregate_units([rows.to_dict("records")], "primary_30s").iloc[0]
    assert aggregate.spectral_sqi_median == pytest.approx(0.15)
    assert aggregate.spectral_sqi_p10 == pytest.approx(0.11)
    assert aggregate.spectral_sqi_fraction_unavailable == pytest.approx(1 / 3)
    assert aggregate.powerline_ratio_median is None
    assert aggregate.powerline_ratio_fraction_unavailable == 1
    stress = aggregate_units([[rows.iloc[1].to_dict()]], "stress_10s").iloc[0]
    for suffix in ("median", "mean", "min", "max", "p10", "p90"):
        assert stress[f"spectral_sqi_{suffix}"] == 0.1


def test_saved_preprocessing_and_platt_replay_are_immutable_and_ordered():
    state = {
        "feature_list": ["b", "a"],
        "imputation_medians": [5, 7],
        "means": [1, 2, 0, 0],
        "scales": [2, 4, 1, 1],
        "classes": [0, 1],
        "coefficients": [1, 2, 3, 4],
        "intercept": -0.5,
        "calibration_coefficient": 0.7,
        "calibration_intercept": -2,
    }
    rows = pd.DataFrame({"a": [10, np.nan], "b": [np.nan, 9]})
    frozen = json.dumps(state)
    transformed = saved_transform(rows, state)
    np.testing.assert_allclose(transformed, [[2, 2, 1, 0], [4, 1.25, 0, 1]])
    expected = 1 / (1 + np.exp(-(0.7 * (transformed @ np.array([1, 2, 3, 4]) - 0.5) - 2)))
    np.testing.assert_allclose(challenge_probability(rows, state), expected)
    assert json.dumps(state) == frozen
    with pytest.raises(ValueError, match="retained"):
        saved_transform(rows.drop(columns="b"), state)


def test_rescue_denominator_keeps_uncovered_qdb_misses_and_staged_rule_preserves_classes():
    rows = rows_for_classes([3, 3, 3, 3, 3, 1, 1, 2, 2])
    rows["qdb_predicted_class"] = [3, 2, 1, 2, 3, 3, 1, 3, 2]
    coverage = np.array([1, 1, 1, 0, 0, 1, 1, 1, 0], bool)
    p = np.array([0.8, 0.8, 0.01, np.nan, np.nan, 0.8, 0.8, 0.01, np.nan])
    original = rows.copy(deep=True)
    rescue, rules = interactions(rows, p, {"frozen": 0.1}, coverage)
    r = rescue["frozen"]
    assert r["QDB_missed"] == 3 and r["uncovered_QDB_misses"] == 1
    assert r["challenge_rescue_count"] == 1
    assert r["challenge_rescue_rate_all_QDB_misses"] == pytest.approx(1 / 3)
    assert r["challenge_rescue_rate_covered_QDB_misses"] == 0.5
    assert r["covered_class_3_contingency"] == {
        "both_detect": 1,
        "QDB_only": 0,
        "Challenge_only": 1,
        "neither_flag": 1,
    }
    assert r["all_class_3_flag_contingency_uncovered_supplies_no_flag"]["neither_flag"] == 2
    full = rules["frozen"]["all_test_windows_uncovered_supplies_no_flag"]
    assert full["staged_rule"]["automatically_reclassified_as_Class_3"] == 0
    assert full["staged_rule"]["new_warning_by_true_native_class"] == {"1": 1, "2": 0, "3": 1}
    assert full["false_positive_interaction_by_native_class"]["1"]["either"]["count"] == 2
    pd.testing.assert_frame_equal(rows, original)


def test_subject_without_positive_class_has_undefined_recall_and_auc():
    metrics = binary_metrics([0, 0, 0], [False, True, False])
    assert metrics["class_3_recall"] is None and metrics["balanced_accuracy"] is None
    assert metrics["specificity"] == pytest.approx(2 / 3)
    assert probability_metrics([0, 0, 0], [0.1, 0.9, 0.2])["AUROC"] is None
