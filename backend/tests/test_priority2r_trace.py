"""Deterministic research trace contracts; production tests and tolerances are unchanged."""

import inspect
import json

import numpy as np
import pytest

from app.processing.peaks import detect_r_peaks
from research.priority2 import evaluation
from research.priority2r import data
from research.priority2r.attribution import ReferenceAttributor
from research.priority2r.case import evaluate
from research.priority2r.data import observed_traces, read_known_record
from research.priority2r.trace import CONFIGS, DetectorConfig, separation_lineage, trace_detector


def waveform(fs=360, seconds=18):
    t = np.arange(round(fs * seconds)) / fs
    result = 0.03 * np.sin(2 * np.pi * 0.27 * t)
    for time in np.arange(0.2, seconds, 0.83):
        result += np.exp(-(((t - time) / 0.017) ** 2))
        result -= 0.2 * np.exp(-(((t - time - 0.03) / 0.013) ** 2))
    return result


def decision_fixture(energy_peaks, waveform_peaks, config=None, *, offset=0):
    # Explicit synthetic downstream-stage injection; no claim about upstream ECG filtering.
    energy, ecg = np.zeros(1200), np.zeros(1200)
    for sample, height in energy_peaks:
        energy[sample] = height
    for sample, height in waveform_peaks:
        ecg[sample] = height
    return trace_detector(ecg, 100, config=config, offset=offset, diagnostic_oracle={"energy": energy})


@pytest.mark.parametrize("fs", [250, 360, 500])
@pytest.mark.parametrize("polarity", [-1, 1])
def test_traced_default_exactly_equals_real_function(fs, polarity):
    ecg = waveform(fs) * polarity
    expected, debug = detect_r_peaks(ecg, fs)
    actual = trace_detector(ecg, fs)
    np.testing.assert_array_equal(expected, actual.final_local)
    assert debug == actual.debug
    np.testing.assert_array_equal(actual.arrays["gradient"], np.gradient(actual.arrays["qrs"]))
    np.testing.assert_array_equal(actual.arrays["squared_gradient"], actual.arrays["gradient"] ** 2)
    assert all(row["decision"] for row in actual.refinements)


@pytest.mark.parametrize("record,channel", [("100", 0), ("104", 0), ("104", 1), ("208", 1)])
def test_representative_full_development_records_equal_production(record, channel):
    recording, _, _, _ = read_known_record("mitdb", record)
    stages, expected, _ = evaluation.core(recording.p_signal[:, channel], recording.fs)
    actual = trace_detector(stages["filtered"], recording.fs)
    np.testing.assert_array_equal(actual.final_local, expected)
    assert actual.debug == detect_r_peaks(stages["filtered"], recording.fs)[1]


def test_flat_shortcut_is_traced_without_invented_stages():
    trace = trace_detector(np.zeros(100), 360)
    assert trace.final_local.size == 0
    assert set(trace.arrays) == {"display_filtered"}
    assert trace.debug == detect_r_peaks(np.zeros(100), 360)[1]


def test_endpoint_only_ablation_keeps_all_internal_arrays_identical():
    args = ([(10, 2), (300, 1)], [(10, 2), (300, 1)])
    base = decision_fixture(*args)
    ablation = decision_fixture(*args, CONFIGS["endpoint_off"])
    assert base.final_local.tolist() == [300]
    assert ablation.final_local.tolist() == [10, 300]
    assert base.refinements[0]["decision"] == "endpoint_rejection"
    assert base.refinements[0]["candidate_energy"] > base.refinements[0]["threshold"]
    for name in base.arrays:
        np.testing.assert_array_equal(base.arrays[name], ablation.arrays[name])
    assert base.blocks == ablation.blocks


def test_separation_logs_actual_winner_and_does_not_call_unused_threshold_causal():
    trace = decision_fixture([(100, 1), (120, 2)], [(100, 1), (120, 2)])
    rows = {r["candidate_local"]: r for r in trace.candidate_rows()}
    assert rows[100]["decision"] == "candidate_distance_suppression"
    assert rows[100]["suppressed_by_local"] == 120
    assert rows[100]["threshold_evaluated"] is False
    assert trace.separated_candidates.tolist() == [120]


def test_separation_ablation_changes_only_candidate_distance():
    args = ([(100, 1), (120, 2)], [(100, 1), (120, 2)])
    base = decision_fixture(*args)
    other = decision_fixture(*args, CONFIGS["candidate_distance_off"])
    assert other.separated_candidates.tolist() == [100, 120]
    for name in ("display_filtered", "qrs", "gradient", "squared_gradient", "energy", "thresholds"):
        np.testing.assert_array_equal(base.arrays[name], other.arrays[name])
    # Post-refinement separation was not silently removed along with candidate separation.
    assert len(other.final_local) == 1


def test_refinement_records_real_window_median_and_displacement():
    trace = decision_fixture([(200, 1)], [(210, 3)])
    event = trace.refinements[0]
    assert event["search_start_local"] == 190 and event["search_end_local"] == 211
    assert event["median_start_local"] == 170 and event["median_end_local"] == 230
    assert event["local_median"] == 0 and event["peak_local"] == 210
    assert event["displacement_samples"] == 10
    other = decision_fixture([(200, 1)], [(210, 3)], CONFIGS["refinement_off"])
    assert other.final_local.tolist() == [200]
    for name in trace.arrays:
        np.testing.assert_array_equal(trace.arrays[name], other.arrays[name])


def test_competition_records_coordinate_inconsistency_and_isolates_correction():
    args = ([(100, 2), (126, 1)], [(109, 2), (119, 3)])
    base = decision_fixture(*args)
    consistent = decision_fixture(*args, CONFIGS["consistent_competition_energy"])
    assert base.final_local.tolist() == [119]
    assert consistent.final_local.tolist() == [109]
    last = base.refinements[-1]
    assert last["previous_refined_energy"] == 0 and last["previous_candidate_energy"] == 2
    assert last["candidate_energy"] == 1 and last["decision"] == "replace_previous"
    assert consistent.refinements[-1]["decision"] == "competition_rejected"
    for name in base.arrays:
        np.testing.assert_array_equal(base.arrays[name], consistent.arrays[name])


@pytest.mark.parametrize("offset", [0, 1, 2879, 2880, 2881, 62000])
def test_global_blocks_are_clipped_to_this_span_only(offset):
    trace = trace_detector(waveform(seconds=9), 360, offset=offset, config=CONFIGS["global_threshold_origin"])
    assigned = np.zeros(len(trace.ecg), dtype=int)
    for block in trace.blocks:
        assert block["anchor_original"] % 2880 == 0
        lo, hi = block["support_start_local"], block["support_end_local"]
        assert 0 <= lo < hi <= len(trace.ecg)
        local = trace.arrays["energy"][lo:hi]
        noise = float(np.median(local))
        expected = max(noise + 0.25 * (float(np.quantile(local, 0.98)) - noise), np.finfo(float).eps)
        assert expected == block["threshold"]
        assigned[block["start_local"] : block["end_local"]] += 1
    np.testing.assert_array_equal(assigned, np.ones(len(assigned), dtype=int))
    assert trace.blocks[-1]["partial_assignment"]
    np.testing.assert_array_equal(trace.final_original, trace.final_local + offset)


def test_threshold_origin_has_no_upstream_effect():
    ecg = waveform()
    base = trace_detector(ecg, 360, offset=91)
    original = trace_detector(ecg, 360, offset=91, config=CONFIGS["global_threshold_origin"])
    for name in ("display_filtered", "qrs", "gradient", "squared_gradient", "energy"):
        np.testing.assert_array_equal(base.arrays[name], original.arrays[name])
    np.testing.assert_array_equal(base.separated_candidates, original.separated_candidates)


def test_each_span_is_independent_of_gap_and_other_span_values():
    raw = waveform(seconds=18)
    spans = [(0, 2800), (2900, len(raw))]
    first, unavailable = observed_traces(raw, 360, spans, CONFIGS["global_threshold_origin"])
    changed = raw.copy()
    changed[2800:2900] = np.nan
    changed[2900:] = 1234  # Opposite observed span cannot affect the first span.
    second, _ = observed_traces(changed, 360, spans, CONFIGS["global_threshold_origin"])
    assert not unavailable
    for name in first[0].arrays:
        np.testing.assert_array_equal(first[0].arrays[name], second[0].arrays[name])
    np.testing.assert_array_equal(first[0].final_original, second[0].final_original)
    assert np.all(first[1].final_original >= 2900)


def test_numerical_unavailability_is_separate_from_observation_and_no_detection():
    raw = waveform(seconds=5)
    traces, unavailable = observed_traces(raw, 360, [(0, 27), (30, 58), (70, 160)])
    assert unavailable == [{"start": 0, "end": 27, "reason": "insufficient_filter_context"}]
    assert [len(trace.ecg) for trace in traces] == [28, 90]
    assert all(len(trace.final_local) == 0 for trace in traces)


@pytest.mark.parametrize("config", list(CONFIGS.values()))
def test_config_serialization_and_reproduction(config):
    restored = DetectorConfig(**json.loads(json.dumps(config.to_dict())))
    assert config == restored
    first = trace_detector(waveform(), 360, config=config)
    second = trace_detector(waveform(), 360, config=restored)
    np.testing.assert_array_equal(first.final_local, second.final_local)
    assert first.refinements == second.refinements


@pytest.mark.parametrize("database,record", [("other", "100"), ("mitdb", "../104"), ("mitdb", "999")])
def test_quarantine_rejects_before_any_dataset_read(database, record, monkeypatch):
    def forbidden(*args):
        raise AssertionError("Must not reach a dataset reader")

    monkeypatch.setattr(data, "read_record", forbidden)
    with pytest.raises(ValueError, match="quarantine"):
        read_known_record(database, record)


def test_frozen_evaluator_and_runtime_input_boundary():
    assert data.frozen_score is evaluation.score
    assert not {"record", "reference", "refs", "symbols"} & set(inspect.signature(trace_detector).parameters)
    assert "diagnostic_oracle" not in inspect.signature(observed_traces).parameters
    for name, config in CONFIGS.items():
        changed = [key for key, value in config.to_dict().items() if DetectorConfig().to_dict()[key] != value]
        assert len(changed) == (0 if name == "baseline" else 1)


def test_equal_priority_distance_replay_matches_installed_scipy():
    from scipy.signal import find_peaks

    energy = np.zeros(300)
    energy[10:290:5] = 1
    raw = find_peaks(energy)[0]
    keep, suppressor = separation_lineage(energy, raw, 25)
    np.testing.assert_array_equal(raw[keep], find_peaks(energy, distance=25)[0])
    assert (suppressor[~keep] >= 0).all()


@pytest.mark.parametrize(
    "energies,wave,reference,expected",
    [
        ([(10, 2)], [(10, 2)], 10, "endpoint_rejection"),
        ([(115, 1), (135, 2)], [(115, 1), (135, 2)], 100, "candidate_distance_suppression"),
        ([(200, 1)], [(210, 3)], 190, "refinement_displacement"),
        ([(200, 1)], [(210, 3)], 180, "returned_outside_tolerance"),
        ([(100, 2), (126, 1)], [(109, 2), (119, 3)], 99, "refined_peak_competition"),
        ([(200, 1)], [(200, 3)], 800, "no_nearby_candidate"),
    ],
)
def test_known_downstream_failure_stages(energies, wave, reference, expected):
    trace = decision_fixture(energies, wave)
    metrics, matches, _, _ = evaluation.score(np.array([reference]), trace.final_local, 100, [(0, 1200)])
    assert metrics["fn"] == 1 and not matches
    row = ReferenceAttributor(trace).reference(reference)
    assert row["stage"] == expected
    if expected != "no_nearby_candidate":
        assert row["evidence_candidate_local"] in row["opportunity_candidates_local"]


def test_constructed_below_threshold_and_positive_ratio():
    energy, ecg = np.ones(1200), np.zeros(1200)
    energy[100] = 1.1
    energy[400:450] = 20
    ecg[100] = 1
    trace = trace_detector(ecg, 100, diagnostic_oracle={"energy": energy})
    row = ReferenceAttributor(trace).reference(100)
    assert row["stage"] == "below_threshold"
    assert row["threshold_was_evaluated"] is True
    assert 0 < row["energy_threshold_ratio"] < 1


def test_matching_conflict_and_match_have_actual_frozen_comparator_evidence():
    trace = decision_fixture([(200, 1)], [(200, 3)], offset=1000)
    refs = np.array([1199, 1200])
    _, matches, _, _ = evaluation.score(refs, trace.final_original, 100, [(1000, 2200)])
    assert matches == {1: 0}
    attribution = ReferenceAttributor(trace)
    assert attribution.reference(1199)["stage"] == "one_to_one_conflict"
    assert attribution.reference(1200, matched_offset=0)["stage"] == "matched"


def test_case_denominators_separate_excluded_and_unavailable_observations():
    short = trace_detector(np.linspace(0, 1, 28), 100, offset=30)
    ordinary = decision_fixture([(200, 1)], [(200, 1)], offset=100)
    spans = [
        {"start": 0, "end": 27, "id": "0:0"},
        {"start": 30, "end": 58, "id": "0:30"},
        {"start": 100, "end": 1300, "id": "0:100"},
    ]
    summary, rows, _, _, _ = evaluate(
        [short, ordinary],
        np.array([10, 28, 44, 300]),
        np.array(["N"] * 4),
        100,
        [],
        spans,
        context={"samples": 1300},
        gaps=[(27, 30), (58, 100)],
    )
    assert [summary[key] for key in ("tp", "fp", "fn")] == [1, 0, 1]
    assert summary["unavailable_observed_references"] == summary["excluded_references"] == 1
    assert [row["stage"] for row in rows] == [
        "observed_unprocessable",
        "gap_excluded",
        "endpoint_rejection",
        "matched",
    ]
    assert rows[-1]["previous_reference_samples"] is None  # No reference RR across a gap.


def test_paired_endpoint_recovery_points_to_actual_rejected_candidate():
    args = ([(10, 2), (300, 1)], [(10, 2), (300, 1)])
    base = decision_fixture(*args)
    variant = decision_fixture(*args, CONFIGS["endpoint_off"])
    refs, symbols = np.array([10, 300]), np.array(["N", "N"])
    spans, context = [{"start": 0, "end": 1200, "id": "0:0"}], {"samples": 1200}
    _, _, _, matches, _ = evaluate([base], refs, symbols, 100, [], spans, context=context)
    summary, rows, _, _, _ = evaluate(
        [variant],
        refs,
        symbols,
        100,
        [],
        spans,
        context=context,
        frozen_matches=matches,
        real_traces=[base],
        full_filtered=base.ecg,
    )
    assert summary["gained_matches"] == 1 and summary["lost_matches"] == 0
    assert rows[0]["candidate_was_frozen_endpoint_rejected"] is True
    assert rows[0]["real_span_display_minus_full_at_detection"] == 0


def test_oracle_stage_substitutions_follow_actual_pipeline():
    from scipy.ndimage import uniform_filter1d

    full = trace_detector(waveform(), 360)
    start, end = 453, 5401
    ecg = full.ecg[start:end]
    qrs = full.arrays["qrs"][start:end]
    oracle_qrs = trace_detector(ecg, 360, offset=start, diagnostic_oracle={"qrs": qrs})
    np.testing.assert_array_equal(oracle_qrs.arrays["qrs"], qrs)
    np.testing.assert_array_equal(
        oracle_qrs.arrays["energy"], uniform_filter1d(np.gradient(qrs) ** 2, size=43)
    )
    overrides = {
        name: full.arrays[name][start:end] for name in ("qrs", "gradient", "squared_gradient", "energy")
    }
    oracle_features = trace_detector(ecg, 360, offset=start, diagnostic_oracle=overrides)
    for name, value in overrides.items():
        np.testing.assert_array_equal(oracle_features.arrays[name], value)
    assert oracle_features.config == DetectorConfig()
    with pytest.raises(ValueError, match="Only QRS/feature"):
        trace_detector(ecg, 360, diagnostic_oracle={"thresholds": np.zeros(len(ecg))})


@pytest.mark.parametrize("fs", [250, 360, 500])
def test_existing_endpoint_rule_has_integer_feasibility_boundary_not_reliability_minimum(fs):
    first_allowed = int(np.ceil(0.25 * fs))
    minimum_with_any_allowed_integer = 2 * first_allowed
    for n in (minimum_with_any_allowed_integer - 1, minimum_with_any_allowed_integer):
        ecg, energy = np.zeros(n), np.zeros(n)
        ecg[first_allowed] = energy[first_allowed] = 1
        trace = trace_detector(ecg, fs, diagnostic_oracle={"energy": energy})
        assert trace.final_local.tolist() == ([] if n < minimum_with_any_allowed_integer else [first_allowed])
