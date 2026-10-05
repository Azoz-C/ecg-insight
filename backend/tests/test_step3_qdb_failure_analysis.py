"""Targeted checks for cache-only, frozen Step-3 analysis."""

from collections import Counter

import numpy as np
import pandas as pd
import pytest

from research import step3_qdb_failure_analysis as step3


@pytest.fixture(scope="module")
def inputs():
    model = step3.read(step3.MODEL)
    windows, segments = step3.load_step2()
    source, split, audit = step3.load_source(model)
    return model, windows, segments, source, split, audit


def test_scalar_inference_order_missingness_and_calibration():
    model = {
        "feature_list": ["b", "a"],
        "imputation_medians": [5, 9],
        "means": [3, 7, 0.25, 0.5],
        "scales": [2, 4, 0.5, 2],
        "coefficients": [[1, 2, 3, 4], [0, 1, -1, 2], [-1, 0, 1, 0]],
        "intercepts": [0.5, -0.5, 0],
        "temperature": 2,
    }
    z, logits, probabilities = step3.manual_inference({"a": None, "b": 7}, model)
    np.testing.assert_array_equal(z, [2, 0.5, -0.5, 0.25])
    np.testing.assert_array_equal(logits, [3, 1, -2.5])
    expected = np.exp([1.5, 0.5, -1.25])
    np.testing.assert_allclose(probabilities, expected / expected.sum(), rtol=0, atol=1e-15)


def test_cached_loading_is_deterministic_and_complete(inputs):
    _, windows, segments, _, _, _ = inputs
    again, again_segments = step3.load_step2()
    pd.testing.assert_frame_equal(windows, again, check_exact=True)
    pd.testing.assert_frame_equal(segments, again_segments, check_exact=True)
    assert windows.subject_id.nunique() == 47
    assert windows.record_id.nunique() == 48
    assert (windows.groupby(["condition", "segment_id"]).size() == 3).all()


def test_representative_runtime_parity_and_fail_closed(inputs, monkeypatch):
    from app.quality import inference

    model, windows, _, source, _, _ = inputs
    parity = step3.parity_gate(windows, source, model)
    assert parity["passed"] and parity["max_error"] < 1e-12
    original = inference.frozen_probabilities

    def corrupt(*args):
        p = original(*args).copy()
        p[:, 0] += 1e-6
        p[:, 1] -= 1e-6
        return p

    monkeypatch.setattr(inference, "frozen_probabilities", corrupt)
    with pytest.raises(ValueError, match="STOP: inference discrepancy"):
        step3.parity_gate(windows, source, model)


def test_transitions_reconcile_to_native_cached_classes(inputs):
    _, windows, _, _, _, _ = inputs
    original = windows[windows.condition == "original"].set_index("window_id").qdb_class.to_dict()
    expected = Counter(
        (row.condition, original[row.window_id], row.qdb_class)
        for row in windows.itertuples()
        if row.condition != "original"
    )
    result = step3.transitions(windows)
    assert len(result) == 18 * 9
    for row in result.itertuples():
        assert row.count == expected[row.condition, row.original_class, row.stressed_class]
    assert result["count"].sum() == 7776


def test_exported_contributions_reconstruct_all_logits_and_margin():
    contributions = pd.read_csv(
        step3.output("step3-qdb-logit-contributions.csv"), float_precision="round_trip"
    )
    windows = pd.read_csv(step3.output("step3-qdb-window-diagnostics.csv"), float_precision="round_trip")
    keys = ["condition", "window_id"]
    sums = (
        contributions.groupby(keys)[
            [
                "class1_contribution",
                "class2_contribution",
                "class3_contribution",
                "class2_minus_class3_contribution",
            ]
        ]
        .sum()
        .sort_index()
    )
    expected = windows.set_index(keys)[["logit1", "logit2", "logit3", "margin23"]].sort_index()
    np.testing.assert_allclose(sums.to_numpy(), expected.to_numpy(), rtol=0, atol=1e-12)
    assert len(contributions) == 8208 * 25
    assert (contributions.groupby(keys).feature.nunique() == 25).all()
    raw = windows[["raw_p1", "raw_p2", "raw_p3"]].to_numpy().argmax(axis=1)
    calibrated = windows[["p1", "p2", "p3"]].to_numpy().argmax(axis=1)
    np.testing.assert_array_equal(raw, calibrated)


def test_source_label_and_split_provenance(inputs):
    _, _, _, source, split, audit = inputs
    assert source.groupby("quality_class").size().to_dict() == {1: 16281, 2: 10052, 3: 5224}
    assert set(source.subject_id) == {s for p in split["partitions"].values() for s in p["subjects"]}
    assert (source.recording_id.str[:3] == source.subject_id).all()
    assert audit["consensus_columns_one_based"] == {"start_sample": 10, "end_sample": 11, "quality_class": 12}
    test_class3 = source[(source.partition == "test") & (source.quality_class == 3)]
    assert len(test_class3) == 244


def test_frozen_models_and_historical_artifacts_match_before_manifest():
    before = step3.read(step3.output("step3-qdb-preservation-before.json"))
    chosen = {
        p: h
        for p, h in before.items()
        if p.startswith("backend/research/reports/step2-")
        or p
        in {
            "backend/research/models/butqdb-sqi-v2-research.json",
            "backend/research/models/challenge2017-noise-sqi-v1.json",
            "backend/research/models/challenge2011-sqi-v2-research.json",
        }
    }
    assert chosen
    for path, expected in chosen.items():
        assert step3.digest(step3.ROOT / path) == expected, path


def test_historical_source_reproduction_gap_is_explicit():
    # Current code is tested behaviorally, never compared to unrelated archived code.
    report = step3.read(step3.ROOT / "docs/step8/historical-source-gap.json")
    assert report["status"] == "unresolved"
    before = step3.read(step3.output("step3-qdb-preservation-before.json"))
    assert report["expected_application_hashes"] == {p: h for p, h in before.items() if p.startswith("backend/app/")}
