"""Synthetic guard contracts, not clinical or accuracy validation."""

from copy import deepcopy

import numpy as np
import pytest

from research.priority6c.guards import ENDPOINTS, apply_guard


def point(sample, fs=250):
    return {
        "sample_index": int(sample), "time_s": sample / fs, "status": "complete", "reason": None,
        "amplitudes": {"raw": 1.0, "filtered": 1.0, "baseline": 1.0, "bandpass": 1.0},
    }


def fixture(fs=250, start=0):
    peaks = [start + fs, start + 2 * fs, start + 3 * fs]
    span = {"id": "span-a", "start": start, "end": start + 4 * fs + 1,
            "channel": "lead-i", "status": "complete"}
    beats = []
    for index, r in enumerate(peaks):
        locations = {
            "p_onset": r - round(0.18 * fs), "p_peak": r - round(0.12 * fs),
            "p_offset": r - round(0.08 * fs), "qrs_onset": r - round(0.04 * fs),
            "q_peak": r - round(0.02 * fs), "r_peak": r, "s_peak": r + round(0.02 * fs),
            "qrs_offset": r + round(0.04 * fs), "t_onset": r + round(0.08 * fs),
            "t_peak": r + round(0.20 * fs), "t_offset": r + round(0.32 * fs),
        }
        metrics = {
            name: {"value_ms": (locations[b] - locations[a]) / fs * 1000,
                   "status": "complete", "reasons": [], "endpoints": [a, b]}
            for name, (a, b) in ENDPOINTS.items()
        }
        beats.append({"sample_index": r, "beat_index": index, "span_id": "span-a", "status": "complete",
                      "landmarks": {k: point(v, fs) for k, v in locations.items()}, "measurements": metrics})
    base = {"sampling_rate": fs, "channel": "lead-i", "coverage": {"provenance": "source", "channel": "lead-i"},
            "region": {"start_sample": start, "end_sample": span["end"]}, "beats": beats}
    qualified = [{"sample_index": r, "span_id": "span-a", "channel": "lead-i"} for r in peaks]
    observed = np.zeros(span["end"], dtype=bool)
    observed[start:span["end"]] = True
    return [base, qualified, [span], observed]


def run(data):
    baseline, peaks, spans, observed = data
    return apply_guard(baseline, qualified_peaks=peaks, qualified_spans=spans, observed=observed)


@pytest.mark.parametrize("fs", [250, 500, 1000])
def test_normal_midpoint_context_preserves_existing_values_without_mutation(fs):
    data = fixture(fs)
    before = deepcopy(data[0])
    result = run(data)
    middle = result["beats"][1]
    assert middle["landmarks"]["p_onset"]["sample_index"] == 2 * fs - round(0.18 * fs)
    assert middle["measurements"] == before["beats"][1]["measurements"]
    assert result["beats"][0]["measurements"]["pr_ms"]["value_ms"] is None
    assert result["beats"][-1]["measurements"]["qt_ms"]["value_ms"] is None
    assert result["region_summary"] is None
    assert data[0] == before


def test_wrong_cycle_candidate_rejected_and_original_preserved_in_audit():
    data = fixture()
    beat = data[0]["beats"][1]
    beat["landmarks"]["t_offset"] = point(650)  # beyond midpoint to R=750
    before = deepcopy(beat["landmarks"]["t_offset"])
    output = run(data)
    out = output["beats"][1]
    assert out["landmarks"]["t_offset"]["status"] == "unavailable"
    assert out["measurements"]["qt_ms"]["value_ms"] is None
    assert any(x["field"] == "t_offset" and x["original"] == before
               and x["reason"] == "t_outside_rr_midpoint_ownership" for x in output["audit"])


def test_extra_qualified_r_peak_shrinks_context_without_replacing_peaks():
    data = fixture()
    data[1].append({"sample_index": 560, "span_id": "span-a", "channel": "lead-i"})
    result = run(data)
    assert result["beats"][1]["landmarks"]["t_peak"]["status"] == "unavailable"
    assert result["beats"][1]["measurements"]["qt_ms"]["value_ms"] is None
    assert data[0]["beats"][1]["landmarks"]["r_peak"]["sample_index"] == 500


def test_unexpected_second_r_inside_qrs_invalidates_all_affected_intervals():
    data = fixture()
    data[1].append({"sample_index": 505, "span_id": "span-a", "channel": "lead-i"})
    out = run(data)
    beat = out["beats"][1]
    assert beat["landmarks"]["qrs_onset"]["reason"] == "unexpected_qualified_r_inside_qrs"
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None
    assert beat["measurements"]["qt_ms"]["value_ms"] is None


def test_missed_r_can_still_leave_wrong_candidate_inside_window():
    # A long detected RR interval can contain an undetected beat. This fixture
    # intentionally demonstrates the guard's limitation, not an accepted truth.
    data = fixture()
    data[1] = [data[1][0], data[1][1], {"sample_index": 1000, "span_id": "span-a", "channel": "lead-i"}]
    data[0]["beats"] = data[0]["beats"][:2]
    data[0]["beats"][1]["landmarks"]["t_offset"] = point(700)
    q_on = data[0]["beats"][1]["landmarks"]["qrs_onset"]["sample_index"]
    data[0]["beats"][1]["measurements"]["qt_ms"]["value_ms"] = (700 - q_on) / 250 * 1000
    result = run(data)
    assert result["beats"][1]["measurements"]["qt_ms"]["status"] == "complete"
    # Therefore no code or report may equate a passing guard with correct cycle association.


def test_duplicate_candidate_reuse_abstains_and_keeps_each_original():
    data = fixture()
    shared = data[0]["beats"][1]["landmarks"]["t_peak"]["sample_index"]
    data[0]["beats"][2]["landmarks"]["p_peak"] = point(shared)
    out = run(data)
    assert out["beats"][1]["landmarks"]["t_peak"]["status"] == "unavailable"
    assert out["beats"][2]["landmarks"]["p_peak"]["status"] == "unavailable"
    assert sum(x["reason"] == "candidate_reused_across_waves" for x in out["audit"]) >= 2


def test_incomplete_wave_and_missing_baseline_metric_are_not_filled():
    data = fixture()
    p = data[0]["beats"][1]["landmarks"]["p_peak"]
    p.update(status="unavailable", sample_index=None, reason="delineator_missing")
    data[0]["beats"][1]["measurements"]["qt_ms"].update(status="unavailable", value_ms=None)
    out = run(data)["beats"][1]
    assert out["landmarks"]["p_onset"]["status"] == "unavailable"
    assert out["measurements"]["pr_ms"]["value_ms"] is None
    assert out["measurements"]["qt_ms"]["value_ms"] is None


@pytest.mark.parametrize("provenance", ["legacy_unknown", "unknown", None])
def test_unknown_provenance_withholds_all_numeric_measurements(provenance):
    data = fixture()
    data[0]["coverage"]["provenance"] = provenance
    out = run(data)
    assert all(m["value_ms"] is None for beat in out["beats"] for m in beat["measurements"].values())
    assert all(beat["landmarks"]["r_peak"]["status"] == "unavailable" for beat in out["beats"])


def test_invalid_or_interpolated_support_breaks_continuous_interval():
    data = fixture()
    data[3][470] = False  # between P onset and QRS onset
    out = run(data)["beats"][1]
    assert out["measurements"]["pr_ms"]["value_ms"] is None
    assert out["measurements"]["qrs_duration_ms"]["value_ms"] is not None


def test_span_half_open_boundaries_and_disconnected_spans():
    data = fixture()
    data[0]["beats"][1]["landmarks"]["t_offset"] = point(data[2][0]["end"])
    out = run(data)["beats"][1]
    assert out["landmarks"]["t_offset"]["reason"] == "wave_outside_qualified_span"
    assert out["measurements"]["qt_ms"]["value_ms"] is None
    data = fixture()
    data[3][550] = False
    out = run(data)["beats"][1]
    # Interval crossing the excluded point cannot produce a numeric QT.
    assert out["measurements"]["qt_ms"]["value_ms"] is None


def test_original_crop_offsets_and_half_open_region_do_not_move_samples():
    data = fixture(start=100)
    data[0]["beats"] = [data[0]["beats"][1]]
    data[0]["region"] = {"start_sample": 599, "end_sample": 601}
    out = run(data)["beats"][0]
    assert out["sample_index"] == 600
    assert out["landmarks"]["p_onset"]["sample_index"] == 555
    assert out["landmarks"]["t_offset"]["sample_index"] == 680


def test_invalid_peak_channel_and_overlapping_spans_rejected():
    data = fixture()
    data[1][0]["channel"] = "lead-ii"
    with pytest.raises(ValueError, match="qualified_peak"):
        run(data)
    data = fixture()
    data[2].append({"id": "span-b", "start": 100, "end": 200, "channel": "lead-i", "status": "complete"})
    with pytest.raises(ValueError, match="overlapping"):
        run(data)


def test_disjoint_spans_do_not_supply_cross_span_neighbor_context():
    data = fixture()
    data[2] = [{"id": "span-a", "start": 0, "end": 600, "channel": "lead-i", "status": "complete"},
               {"id": "span-b", "start": 600, "end": 1001, "channel": "lead-i", "status": "complete"}]
    data[1][2]["span_id"] = "span-b"
    data[0]["beats"][2]["span_id"] = "span-b"
    result = run(data)
    assert result["beats"][1]["measurements"]["qt_ms"]["value_ms"] is None
    assert result["beats"][2]["measurements"]["pr_ms"]["value_ms"] is None


def test_nonclinical_q_s_points_outside_qrs_are_rejected_individually():
    data = fixture()
    data[0]["beats"][1]["landmarks"]["q_peak"] = point(900)
    data[0]["beats"][1]["landmarks"]["s_peak"] = point(-1)
    beat = run(data)["beats"][1]
    assert beat["landmarks"]["q_peak"]["status"] == "unavailable"
    assert beat["landmarks"]["s_peak"]["status"] == "unavailable"
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is not None


def test_unavailable_measurement_cannot_keep_a_numeric_value():
    data = fixture()
    data[0]["beats"][1]["measurements"]["qt_ms"]["status"] = "unavailable"
    result = run(data)
    assert result["beats"][1]["measurements"]["qt_ms"]["value_ms"] is None
    assert any(x["reason"] == "unavailable_metric_contains_value" for x in result["audit"])


def test_malformed_unavailable_points_are_sanitized_and_preserved_in_audit():
    data = fixture()
    original = data[0]["beats"][1]["landmarks"]["p_peak"]
    original["status"] = "unavailable"  # retained numeric sample, time and amplitudes
    raw = deepcopy(original)
    result = run(data)
    point_after = result["beats"][1]["landmarks"]["p_peak"]
    assert point_after["status"] == "unavailable"
    assert point_after["sample_index"] is None and point_after["time_s"] is None
    assert all(value is None for value in point_after["amplitudes"].values())
    assert result["beats"][1]["measurements"]["pr_ms"]["value_ms"] is None
    assert any(x["field"] == "p_peak" and x["reason"] == "malformed_unavailable_landmark"
               and x["original"] == raw for x in result["audit"])
    assert original == raw  # caller data was not modified


def test_missing_landmarks_and_metrics_are_explicitly_unavailable():
    data = fixture()
    del data[0]["beats"][1]["landmarks"]["t_offset"]
    del data[0]["beats"][1]["measurements"]["pr_ms"]
    data[0]["beats"][1]["measurements"]["qt_ms"] = 150
    result = run(data)
    beat = result["beats"][1]
    assert beat["landmarks"]["t_offset"]["reason"] == "missing_or_invalid_landmark"
    for name in ("pr_ms", "qt_ms"):
        assert beat["measurements"][name]["status"] == "unavailable"
        assert beat["measurements"][name]["value_ms"] is None
        assert beat["measurements"][name]["reasons"] == ["missing_or_invalid_measurement"]
        assert any(x["field"] == name and x["reason"] == "missing_or_invalid_measurement"
                   for x in result["audit"])


def test_invalid_landmark_and_measurement_collections_fail_closed():
    data = fixture()
    data[0]["beats"][1]["landmarks"] = None
    data[0]["beats"][1]["measurements"] = None
    result = run(data)
    beat = result["beats"][1]
    assert all(point["status"] == "unavailable" and point["sample_index"] is None
               for point in beat["landmarks"].values())
    assert all(metric["status"] == "unavailable" and metric["value_ms"] is None
               for metric in beat["measurements"].values())
    assert any(x["reason"] == "invalid_landmark_collection" for x in result["audit"])
    assert any(x["reason"] == "invalid_measurement_collection" for x in result["audit"])


def test_mismatched_source_channel_and_timestamp_fail_closed():
    data = fixture()
    data[0]["coverage"]["channel"] = "lead-ii"
    result = run(data)
    assert all(m["value_ms"] is None for b in result["beats"] for m in b["measurements"].values())
    assert any(x["reason"] == "source_validity_channel_mismatch" for x in result["audit"])
    data = fixture()
    data[0]["beats"][1]["landmarks"]["p_onset"]["time_s"] = 900
    result = run(data)
    assert result["beats"][1]["landmarks"]["p_onset"]["reason"] == "point_time_mapping_invalid"
    assert result["beats"][1]["measurements"]["pr_ms"]["value_ms"] is None


def test_half_open_region_rejects_beat_at_end_and_invalid_region():
    data = fixture()
    data[0]["region"]["end_sample"] = 750
    with pytest.raises(ValueError, match="half_open_region"):
        run(data)
    data = fixture()
    data[0]["region"]["end_sample"] = len(data[3]) + 1
    with pytest.raises(ValueError, match="half_open_region"):
        run(data)


def test_short_rr_and_malformed_endpoint_identity_abstain():
    data = fixture()
    data[1].append({"sample_index": 550, "span_id": "span-a", "channel": "lead-i"})
    data[0]["beats"][1]["measurements"]["qrs_duration_ms"]["endpoints"] = ["qrs_onset", "t_offset"]
    beat = run(data)["beats"][1]
    assert beat["measurements"]["qt_ms"]["value_ms"] is None
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, 0, True, 999])
def test_invalid_or_mismatched_baseline_metrics_abstain(value):
    data = fixture()
    data[0]["beats"][1]["measurements"]["qt_ms"]["value_ms"] = value
    result = run(data)
    assert result["beats"][1]["measurements"]["qt_ms"]["value_ms"] is None
    assert any(x["field"] == "qt_ms" for x in result["audit"])


def test_boolean_mask_and_rate_validation():
    data = fixture()
    data[3] = [1] * len(data[3])
    with pytest.raises(ValueError, match="boolean"):
        run(data)
    data = fixture()
    data[0]["sampling_rate"] = float("nan")
    with pytest.raises(ValueError, match="sampling_rate"):
        run(data)


def test_extreme_finite_sampling_rate_cannot_emit_overflowed_measurements():
    data = fixture()
    data[0]["sampling_rate"] = 1e-320
    result = run(data)
    assert all(m["value_ms"] is None for beat in result["beats"] for m in beat["measurements"].values())
