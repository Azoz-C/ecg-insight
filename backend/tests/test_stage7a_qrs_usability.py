"""Targeted validity, feature, weighting and subject-leakage safeguards only."""

from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from research import stage7a_model as model
from research.stage7a_qrs_usability import apply_model, header_calibration, metric_set, waveform_identity


@pytest.fixture
def native():
    subjects = ["100"] * 4 + ["103"] * 4 + ["105"] * 4
    labels = [1, 2, 3, 3, 1, 1, 2, 2, 1, 3, 3, 3]
    frame = pd.DataFrame(
        {
            "subject_id": subjects,
            "quality_class": labels,
            "dataset_source": "BUT_QDB",
            "feature_version": model.FEATURE_VERSION,
            "stage0_status": "available",
            "label_eligible": True,
            "spectral_sqi": [0.8, 0.6, 0.1, 0.2, 0.8, 0.7, 0.6, 0.5, 0.8, 0.1, 0.2, 0.3],
            "detector_agreement_sqi": [0.9, 0.8, 0.1, 0.2, 0.9, 0.8, 0.8, 0.7, 0.9, 0.2, 0.2, 0.3],
            "template_correlation_mean": [0.9, np.nan, 0.2, 0.3, 0.9, 0.9, 0.8, 0.7, 0.9, 0.2, 0.1, np.nan],
            "template_correlation_median": 999,
            "baseline_wander_ratio": 999,
        }
    )
    return frame


@pytest.mark.parametrize(
    "raw,status,reason",
    [
        ([], "signal_invalid", "no_information"),
        ([np.nan] * 1000, "signal_invalid", "no_information"),
        ([np.inf, -np.inf] * 500, "signal_invalid", "no_information"),
        (np.zeros(1000), "signal_invalid", "constant_no_information"),
        (np.full(1000, 17.0), "signal_invalid", "constant_no_information"),
        (np.arange(1000) * 1e-300, "available", "signal_available"),
        (np.array([1.0] * 999 + [np.nan]), "cannot_evaluate", "incomplete_nonfinite_input"),
        (np.array([1.0] * 999 + [np.inf]), "cannot_evaluate", "incomplete_nonfinite_input"),
        (np.sin(np.arange(1000) / 13), "available", "signal_available"),
        (np.tile([-1, 1], 500), "available", "signal_available"),
        (np.tile([-1e308, 1e308], 500), "available", "signal_available"),
        (np.arange(900), "cannot_evaluate", "unsupported_duration"),
        (None, "cannot_evaluate", "invalid_input_or_timebase"),
        ("unreadable", "cannot_evaluate", "invalid_input_or_timebase"),
        (np.zeros((2, 1000)), "cannot_evaluate", "invalid_input_or_timebase"),
    ],
)
def test_stage0_routing(raw, status, reason):
    result = model.stage0(raw, 100)
    assert result["stage0_status"] == status
    assert result["reason"] == reason


def test_native_header_gain_and_offset_are_not_assumed_constant():
    assert header_calibration(["record.dat", "16", "1.996(-12200)/uV"]) == (1.996, -12200)
    assert header_calibration(["record.dat", "16", "0.99998(0)/uV"]) == (0.99998, 0)
    with pytest.raises(ValueError, match="gain"):
        header_calibration(["record.dat", "16", "0(0)/uV"])


def test_canonical_waveform_identity_respects_header_conversion():
    raw = np.arange(1000, dtype=np.int16)
    encoded = 2 * raw + 100
    assert model.stage0(encoded, 100)["stage0_status"] == "available"
    assert waveform_identity(raw, 1, 0) == waveform_identity(encoded, 2, 100)
    assert waveform_identity(raw, 1, 0) != waveform_identity(encoded, 1, 0)


@pytest.mark.parametrize("fs", [0, -1, np.nan, np.inf, None, "invalid"])
def test_invalid_sampling_rate(fs):
    result = model.stage0(np.arange(1000), fs)
    assert result["stage0_status"] == "cannot_evaluate"
    assert result["reason"] == "invalid_input_or_timebase"


def test_raw_equality_before_float_conversion_and_missing_sentinel():
    values = np.full(1000, 2**53, dtype=np.uint64)
    values[-1] += 1
    assert model.stage0(values, 100)["stage0_status"] == "available"
    assert (
        model.stage0(np.full(1000, -32768, dtype=np.int16), 100, missing_sentinel=-32768)["reason"]
        == "no_information"
    )
    partial = np.arange(1000, dtype=np.int16)
    partial[-1] = -32768
    result = model.stage0(partial, 100, missing_sentinel=-32768)
    assert result["finite_fraction"] == 0.999
    assert result["reason"] == "incomplete_nonfinite_input"


def test_timestamps_and_native_sample_rounding():
    raw = np.sin(np.arange(1000) / 17)
    times = np.arange(1000) / 100
    assert model.stage0(raw, 100, times)["stage0_status"] == "available"
    changed = times.copy()
    changed[100] += 0.002
    assert model.stage0(raw, 100, changed)["reason"] == "invalid_input_or_timebase"
    assert model.stage0(raw, 100, times[:-1])["stage0_status"] == "cannot_evaluate"
    assert model.stage0(raw, 100, times[::-1])["stage0_status"] == "cannot_evaluate"
    assert model.stage0(np.arange(603), 60.25)["reason"] == "unsupported_duration"
    assert model.stage0(np.arange(round(10 * 60.25)), 60.25)["stage0_status"] == "available"


def test_stage_a_never_runs_after_gate_failure(monkeypatch):
    score = Mock(side_effect=AssertionError("Learned inference must not run"))
    monkeypatch.setattr(model, "score_features", score)
    result = model.assess_stage_a(np.zeros(1000), 100, {})
    assert result["stage_a_status"] == "not_run"
    assert result["p_qrs_unreliable"] is None
    assert result["predicted_unreliable"] is None
    score.assert_not_called()


def test_exact_target_mapping_and_label_eligibility(native):
    np.testing.assert_array_equal(model.native_targets([1, 2, 3]), [0, 0, 1])
    with pytest.raises(ValueError, match="unambiguous"):
        model.native_targets([0, 1, 2, 3])
    native.loc[0, "quality_class"] = 0
    native.loc[1, "label_eligible"] = False
    native.loc[2, "stage0_status"] = "signal_invalid"
    assert model.eligible_mask(native).tolist() == [False] * 3 + [True] * 9
    with pytest.raises(ValueError, match="unannotated or mixed"):
        model.fit_stage_a(native)


def test_only_three_predictors_and_unscaled_flags(native):
    state = model.fit_stage_a(native)
    assert state["feature_names"] == ["spectral_sqi", "detector_agreement_sqi", "template_correlation_mean"]
    assert state["feature_order"] == list(model.FEATURES + model.MISSING_FLAGS)
    assert len(state["coefficients"]) == 6
    assert not any("median" in name or "baseline" in name for name in state["feature_order"])
    values, missing, _ = model.values_and_patterns(native)
    transformed = model.transform(values, np.array(state["imputation_medians"]))
    np.testing.assert_array_equal(transformed[:, 3:], missing.astype(float))
    np.testing.assert_array_equal(transformed[:, :2], values[:, :2])
    changed = native.copy()
    changed["template_correlation_median"] = -1e100
    changed["baseline_wander_ratio"] = -1e100
    np.testing.assert_array_equal(
        model.score_features(state, native)[0], model.score_features(state, changed)[0]
    )


def test_weights_formula_mean_class_mass_and_fold_recomputation(native):
    y = model.native_targets(native.quality_class)
    weights, summary = model.subject_class_weights(native.subject_id, y)
    assert weights.mean() == pytest.approx(1)
    assert weights[y == 0].sum() == pytest.approx(len(y) / 2)
    assert weights[y == 1].sum() == pytest.approx(len(y) / 2)
    assert summary["contributing_subjects"] == {"0": 3, "1": 2}
    subset = native[native.subject_id.ne("103")]
    state = model.fit_stage_a(subset, ["103"])
    assert state["weighting"]["contributing_subjects"] == {"0": 2, "1": 2}
    sliced = weights[native.subject_id.ne("103")]
    fold_weights, _ = model.subject_class_weights(
        subset.subject_id, model.native_targets(subset.quality_class)
    )
    assert not np.allclose(sliced / sliced.mean(), fold_weights)
    for subject, row in state["weighting"]["per_subject"].items():
        assert subject in {"100", "105"}
        assert row["weight_mass"]["0"] == pytest.approx(len(subset) / 4)
        assert row["weight_mass"]["1"] == pytest.approx(len(subset) / 4)


def test_imputation_and_patterns_from_fit_only(native):
    training = native[native.subject_id.ne("103")]
    state = model.fit_stage_a(training, ["103"])
    np.testing.assert_array_equal(
        state["imputation_medians"], np.nanmedian(training[list(model.FEATURES)], axis=0)
    )
    held = native[native.subject_id.eq("103")].copy()
    held.loc[:, list(model.FEATURES)] = 1e100
    state2 = model.fit_stage_a(training, ["103"])
    assert state["imputation_medians"] == state2["imputation_medians"]
    assert state["coefficients"] == state2["coefficients"]
    assert state["training_subjects"] == state["imputation_fit_subjects"] == ["100", "105"]
    with pytest.raises(ValueError, match="held-out"):
        model.fit_stage_a(native, ["103"])


@pytest.mark.parametrize("subject", model.VALIDATION + model.TEST)
def test_benchmark_subjects_cannot_enter_fit(native, subject):
    native.loc[0, "subject_id"] = subject
    with pytest.raises(ValueError, match="Non-development"):
        model.fit_stage_a(native)


def test_external_source_and_all_missing_training_feature_fail(native):
    changed = native.copy()
    changed.loc[0, "dataset_source"] = "external"
    with pytest.raises(ValueError, match="source"):
        model.fit_stage_a(changed)
    changed = native.copy()
    changed["detector_agreement_sqi"] = np.nan
    with pytest.raises(ValueError, match="All-missing training feature"):
        model.fit_stage_a(changed)


def test_unsupported_scoring_feature_version(native):
    state = model.fit_stage_a(native)
    native["feature_version"] = "unsupported"
    with pytest.raises(ValueError, match="input feature version"):
        model.score_features(state, native)


def test_unknown_missingness_abstains_and_ranges_are_not_clamped(native):
    state = model.fit_stage_a(native)
    frame = pd.DataFrame(
        [
            [0.5, np.nan, 0.8],
            [np.nan, np.nan, np.nan],
            [1.1, 0.8, 0.9],
            [0.5, 0.8, np.nan],
        ],
        columns=model.FEATURES,
    )
    before = frame.copy()
    probability, reasons, patterns = model.score_features(state, frame)
    assert reasons.tolist() == [
        "unseen_missingness_pattern",
        "no_core_evidence",
        "unsupported_feature_value",
        "available",
    ]
    assert np.isnan(probability[:3]).all() and np.isfinite(probability[3])
    assert patterns[0] == "010" and patterns[3] == "001"
    pd.testing.assert_frame_equal(frame, before)


def test_determinism_and_all_input_accounting(native):
    first, second = model.fit_stage_a(native), model.fit_stage_a(native)
    assert first["config"] == second["config"] == model.CONFIG
    assert first["coefficients"] == second["coefficients"]
    assert first["intercept"] == second["intercept"]
    native.loc[2, "stage0_status"] = "signal_invalid"
    scored = apply_model(first, native)
    assert pd.isna(scored.loc[2, "p_qrs_unreliable"])
    metric = metric_set(scored)
    assert metric["native_windows"] == 12 and metric["scored_windows"] == 11
    assert metric["unscored_unreliable"] == 1
    single = metric_set(scored[scored.subject_id.eq("103")])
    assert single["sensitivity"] is None and single["auroc"] is None and single["average_precision"] is None
