"""Targeted Step-4 safeguards: weighting, selection, provenance and cached matching."""

import ast
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research.step4_qdb_target_audit import (
    balanced_weights,
    rescore_peaks,
    select_native,
    select_severe,
    verify_native_labels,
    weighted_quantiles,
)


def test_subject_balance_is_distribution_weighting_and_replication_invariant():
    frame = pd.DataFrame(
        {"subject_id": ["105"] * 90 + ["111"] * 2 + ["122"] * 2, "sqi": [0.0] * 90 + [10.0, 20.0, 30.0, 40.0]}
    )
    valid, weights = balanced_weights(frame, "sqi")
    assert np.allclose(pd.Series(weights).groupby(valid.subject_id).sum(), 1 / 3)
    assert np.array_equal(weighted_quantiles(valid.sqi, weights), [0, 10, 30])
    assert weighted_quantiles(valid.sqi, np.ones(len(valid)))[1] == 0
    replicated = pd.concat([frame, frame[frame.subject_id == "105"]] * 3, ignore_index=True)
    valid2, weights2 = balanced_weights(replicated, "sqi")
    assert np.array_equal(weighted_quantiles(valid2.sqi, weights2), [0, 10, 30])


def test_missing_subjects_are_not_imputed_into_descriptive_reference():
    frame = pd.DataFrame({"subject_id": ["a", "a", "b", "c"], "sqi": [np.nan, 4, 8, np.nan]})
    valid, weights = balanced_weights(frame, "sqi")
    assert valid.subject_id.tolist() == ["a", "b"]
    assert np.array_equal(weights, [0.5, 0.5])
    assert np.isnan(weighted_quantiles([np.nan], [1])).all()


def test_cached_peak_rescoring_uses_native_edges_and_inclusive_tolerance():
    # For window 1 at fs=100: score [1025,1975), not the whole 30 seconds.
    result = rescore_peaks(
        [1024, 1025, 1200, 1500, 1700, 1974, 1975], [1025, 1215, 1516, 1974, 1975], 100, window_index=1
    )
    assert (result["tp"], result["fp"], result["fn"]) == (3, 1, 2)
    assert result["sensitivity"] == 3 / 5
    assert result["ppv"] == 3 / 4
    assert result["f1"] == 6 / 9
    assert np.isnan(rescore_peaks([], [], 360)["f1"])


def test_matching_is_unique_and_does_not_transfer_30s_outcome():
    result = rescore_peaks([100, 100, 200], [100, 100, 110, 200], 100)
    assert (result["tp"], result["fp"], result["fn"]) == (2, 1, 0)
    whole = rescore_peaks([900, 1100], [910, 1110], 100, seconds=30)
    part = rescore_peaks([900, 1100], [910, 1110], 100)
    assert whole["tp"] == 2 and part["tp"] == 1


def native_fixture():
    rows = []
    for subject, size in (("105", 30), ("113", 2)):
        for cls in (1, 2, 3):
            for i in range(size):
                start = 10000 * (4 * i + cls)
                rows.append(
                    {
                        "subject_id": subject,
                        "recording_id": subject + "001",
                        "quality_class": cls,
                        "start_sample": start,
                        "end_sample": start + 10000,
                        "sampling_rate": 1000,
                        "native_id": f"{subject}001:{start}",
                        "p3": i / size,
                    }
                )
    return pd.DataFrame(rows)


def test_native_selection_is_capped_deterministic_and_probability_blind():
    frame = native_fixture()
    selected, pairs = select_native(frame)
    shuffled = frame.sample(frac=1, random_state=7).copy()
    shuffled["p3"] = 1 - shuffled.p3
    repeat, repeat_pairs = select_native(shuffled)
    assert selected.native_id.tolist() == repeat.native_id.tolist()
    assert pairs.matched_id.tolist() == repeat_pairs.matched_id.tolist()
    assert selected[selected.quality_class == 3].groupby("subject_id").size().to_dict() == {
        "105": 15,
        "113": 2,
    }
    assert not selected.native_id.duplicated().any()
    assert pairs.same_record.all()


def test_native_label_verification_rejects_crossing_and_wrong_labels():
    frame = native_fixture().iloc[:1].copy()
    rid, start = frame.recording_id.iloc[0], frame.start_sample.iloc[0]
    correct = {rid: [(0, start + 10000, 1)]}
    assert verify_native_labels(frame, correct) == 1
    with pytest.raises(ValueError, match="crosses"):
        verify_native_labels(frame, {rid: [(0, start + 9999, 1)]})
    with pytest.raises(ValueError, match="changed"):
        verify_native_labels(frame, {rid: [(0, start + 10000, 3)]})


def test_stress_selection_spans_subjects_without_probability_or_f1_ranking():
    rows = []
    for noise in ("ma", "em"):
        for s in range(15):
            for i, (sensitivity, ppv, delta) in enumerate(((0.5, 0.8, -0.3), (1.0, 1.0, 0))):
                rows.append(
                    {
                        "stress_id": f"{s}:{i}:{noise}",
                        "subject_id": str(s),
                        "noise_type": noise,
                        "sensitivity": sensitivity,
                        "ppv": ppv,
                        "f1_change_from_original": delta,
                        "p3": s / 15,
                    }
                )
    frame = pd.DataFrame(rows)
    first, coverage = select_severe(frame)
    shuffled = frame.sample(frac=1, random_state=2).assign(p3=0.0)
    second, _ = select_severe(shuffled)
    assert first.stress_id.tolist() == second.stress_id.tolist()
    assert len(first) == 40 and all(row["eligible_subjects"] == 15 for row in coverage)
    assert not first.duplicated(["subject_id", "noise_type", "subset"]).any()


def test_step4_modules_have_no_training_detector_or_feature_extraction_calls():
    folder = Path(__file__).parents[1] / "research"
    forbidden = {
        "fit",
        "fit_transform",
        "partial_fit",
        "extract_features",
        "detect_r_peaks",
        "xqrs_detect",
        "gqrs_detect",
        "detector_agreement",
        "infer_segment",
        "spectral_features",
        "morphology_features",
        "resample",
        "resample_poly",
    }
    for path in folder.glob("step4_*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        called = {
            node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, (ast.Attribute, ast.Name))
        }
        assert not (called & forbidden), f"Forbidden inference/fitting in {path.name}"
