from copy import deepcopy

import numpy as np
import pytest

from app.processing.delineation import HYBRID_METHOD, METHOD
from research.priority6c.qrs_disagreement import qrs_disagreement_guard


def point(sample, fs, status="complete"):
    return {
        "sample_index": sample,
        "time_s": sample / fs if sample is not None else None,
        "amplitudes": {x: 0.0 for x in ("raw", "filtered", "baseline", "bandpass")},
        "status": status,
        "reason": None if status == "complete" else "missing",
    }


def fixture(fs=250, delta=2):
    names = {
        "p_onset": 65,
        "p_peak": 70,
        "p_offset": 75,
        "qrs_onset": 90,
        "q_peak": 95,
        "r_peak": 100,
        "s_peak": 105,
        "qrs_offset": 110,
        "t_onset": 120,
        "t_peak": 130,
        "t_offset": 140,
    }
    landmarks = {k: point(v, fs) for k, v in names.items()}
    endpoints = {
        "pr_ms": ("p_onset", "qrs_onset"),
        "qrs_duration_ms": ("qrs_onset", "qrs_offset"),
        "qt_ms": ("qrs_onset", "t_offset"),
        "p_duration_ms": ("p_onset", "p_offset"),
    }
    metrics = {
        k: {
            "value_ms": (names[b] - names[a]) / fs * 1000,
            "status": "complete",
            "reasons": [],
            "endpoints": [a, b],
        }
        for k, (a, b) in endpoints.items()
    }
    beat = {
        "beat_index": 2,
        "sample_index": 100,
        "span_id": "i:0",
        "status": "complete",
        "landmarks": landmarks,
        "measurements": metrics,
    }
    baseline = {
        "method": HYBRID_METHOD,
        "method_version": "0.3.0",
        "channel": "i",
        "sampling_rate": fs,
        "region": {"start_sample": 0, "end_sample": 200},
        "coverage": {"channel": "i", "provenance": "source"},
        "status": "complete",
        "reasons": [],
        "region_summary": {"stale": True},
        "beats": [beat],
    }
    dwt = deepcopy(baseline)
    dwt["method"] = METHOD
    dwt["beats"][0]["landmarks"]["qrs_onset"] = point(90 + delta, fs)
    peaks = [{"sample_index": x, "span_id": "i:0", "channel": "i"} for x in (50, 100, 150)]
    spans = [{"id": "i:0", "start": 0, "end": 200, "channel": "i", "status": "complete"}]
    return baseline, dwt, peaks, spans, np.ones(200, dtype=bool)


def run(args):
    baseline, dwt, peaks, spans, observed = args
    return qrs_disagreement_guard(
        baseline, dwt, qualified_peaks=peaks, qualified_spans=spans, observed=observed
    )


@pytest.mark.parametrize("fs,delta", [(250, 2), (500, 4), (360, 2)])
def test_preserves_agreed_source_qrs_only_without_mutation(fs, delta):
    args = fixture(fs, delta)
    original = deepcopy(args[:4])
    result = run(args)
    beat = result["beats"][0]
    assert args[:4] == original
    assert beat["landmarks"]["qrs_onset"]["sample_index"] == 90
    assert beat["landmarks"]["qrs_offset"]["sample_index"] == 110
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] == pytest.approx(20 / fs * 1000)
    assert all(
        beat["landmarks"][x]["sample_index"] is None for x in ("p_onset", "q_peak", "s_peak", "t_offset")
    )
    assert all(beat["measurements"][x]["value_ms"] is None for x in ("pr_ms", "qt_ms", "p_duration_ms"))
    assert result["region_summary"] is None
    assert result["research_audit"][0]["raw_landmarks"]["p_onset"]["sample_index"] == 65


@pytest.mark.parametrize("fs,delta", [(250, 3), (500, 5), (360, 3)])
def test_disagreement_abstains_and_retains_originals_in_audit(fs, delta):
    result = run(fixture(fs, delta))
    beat = result["beats"][0]
    assert beat["landmarks"]["qrs_onset"]["sample_index"] is None
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None
    assert result["research_audit"][-1]["reason"] == "dwt_hybrid_onset_disagreement"
    assert result["research_audit"][-1]["raw_onset"]["sample_index"] == 90


def test_unknown_provenance_mismatch_and_boolean_mask_fail_closed():
    args = fixture()
    args[0]["coverage"]["provenance"] = "unknown"
    with pytest.raises(ValueError, match="source_validity_required"):
        run(args)
    args = fixture()
    args[1]["channel"] = "other"
    with pytest.raises(ValueError, match="mismatched_channel"):
        run(args)
    args = list(fixture())
    args[4] = np.ones(200)
    with pytest.raises(ValueError, match="boolean_observed"):
        run(args)


def test_cross_gap_overlapping_spans_and_half_open_bounds():
    args = fixture()
    args[4][95] = False
    result = run(args)
    assert result["beats"][0]["landmarks"]["qrs_onset"]["reason"] == "onset_context_not_observed"
    args = fixture()
    args[3].append({"id": "bad", "start": 180, "end": 200, "channel": "i", "status": "complete"})
    with pytest.raises(ValueError, match="overlapping_qualified_spans"):
        run(args)
    args = fixture()
    args[0]["region"]["end_sample"] = 100
    args[1]["region"]["end_sample"] = 100
    with pytest.raises(ValueError, match="beat_outside_half_open_region"):
        run(args)


def test_unexpected_r_and_invalid_offset_are_not_retained_even_if_onset_fails():
    args = fixture(delta=3)
    args[0]["beats"][0]["landmarks"]["qrs_offset"] = point(180, 250)
    result = run(args)
    beat = result["beats"][0]
    assert beat["landmarks"]["qrs_onset"]["sample_index"] is None
    assert beat["landmarks"]["qrs_offset"]["sample_index"] is None
    assert result["research_audit"][-1]["raw_offset"]["sample_index"] == 180
    args = fixture()
    args[2].append({"sample_index": 95, "span_id": "i:0", "channel": "i"})
    assert run(args)["beats"][0]["landmarks"]["qrs_onset"]["reason"] == "intervening_qualified_r_peak"


def test_malformed_measurements_and_timestamps_abstain():
    args = fixture()
    args[0]["beats"][0]["measurements"]["qrs_duration_ms"]["value_ms"] = float("inf")
    assert run(args)["beats"][0]["landmarks"]["qrs_onset"]["reason"] == "qrs_duration_inconsistent"
    args = fixture()
    args[0]["beats"][0]["measurements"]["qrs_duration_ms"]["endpoints"] = ["p_onset", "qrs_offset"]
    assert run(args)["beats"][0]["landmarks"]["qrs_onset"]["reason"] == "qrs_measurement_endpoint_mismatch"
    args = fixture()
    args[1]["beats"][0]["landmarks"]["qrs_onset"]["time_s"] = 12
    assert run(args)["beats"][0]["landmarks"]["qrs_onset"]["reason"] == "point_time_mapping_invalid"


def test_unobserved_or_misaligned_r_is_unavailable():
    args = fixture()
    args[4][100] = False
    beat = run(args)["beats"][0]
    assert beat["landmarks"]["r_peak"]["sample_index"] is None
    assert beat["landmarks"]["qrs_offset"]["sample_index"] is None
    args = fixture()
    args[1]["beats"][0]["sample_index"] = 101
    with pytest.raises(ValueError, match="unaligned_beats"):
        run(args)


def test_missing_onset_and_invalid_offset_keep_distinct_reasons_and_audit():
    args = fixture()
    args[1]["beats"][0]["landmarks"]["qrs_onset"] = point(None, 250, status="unavailable")
    args[0]["beats"][0]["landmarks"]["qrs_offset"] = point(180, 250)
    result = run(args)
    beat = result["beats"][0]
    audit = result["research_audit"][-1]
    assert beat["landmarks"]["qrs_onset"]["reason"] == "onset_candidate_unavailable"
    assert beat["landmarks"]["qrs_offset"]["reason"] == "qrs_offset_or_support_invalid"
    assert audit["raw_qrs_duration"]["value_ms"] == 80
    assert audit["offset_reason"] == "qrs_offset_or_support_invalid"
    assert "qrs_offset_or_support_invalid" in beat["measurements"]["qrs_duration_ms"]["reasons"]


def test_complete_null_metric_is_not_treated_as_valid():
    args = fixture()
    args[0]["beats"][0]["measurements"]["qrs_duration_ms"]["value_ms"] = None
    beat = run(args)["beats"][0]
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None
    assert beat["measurements"]["qrs_duration_ms"]["status"] == "unavailable"


def test_cropped_region_preserves_source_indices_and_qualified_context():
    args = fixture()
    for result in args[:2]:
        result["region"] = {"start_sample": 100, "end_sample": 101}
    beat = run(args)["beats"][0]
    assert beat["sample_index"] == 100
    assert beat["landmarks"]["qrs_onset"]["sample_index"] == 90
    assert beat["landmarks"]["qrs_onset"]["time_s"] == 90 / 250
