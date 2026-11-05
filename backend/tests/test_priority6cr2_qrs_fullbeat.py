"""Synthetic full-beat contracts; not ECG physiological verification."""

from copy import deepcopy

import numpy as np
import pytest
from test_priority6c_guards import fixture

import research.priority6cr2.qrs_fullbeat as fullbeat


def _run(data, signal=None):
    baseline, peaks, spans, observed = data
    if signal is None:
        signal = np.zeros(len(observed), dtype=float)
    return fullbeat.refine_fullbeat(baseline, qualified_peaks=peaks, qualified_spans=spans,
                                    observed=observed, signal=signal)


def _proposal(monkeypatch, on, off):
    monkeypatch.setattr(fullbeat, "refine_qrs", lambda *args, **kwargs: {
        "onset": on, "offset": off, "audit": {"decision": "synthetic_proposal"},
    })


def test_real_wave_relocates_and_recomputes_dependent_metrics_without_mutation():
    data = fixture()
    before = deepcopy(data[0])
    signal = np.zeros(len(data[3]))
    # Original-grid triangle entirely inside the middle beat's QRS context.
    signal[493:501] = np.linspace(0, 1, 8)
    signal[501:509] = np.linspace(1, 0, 8)
    result = _run(data, signal)
    beat = result["beats"][1]
    onset, offset = [beat["landmarks"][field]["sample_index"] for field in ("qrs_onset", "qrs_offset")]
    assert (onset, offset) != (490, 510)
    assert 480 < onset <= 500 <= offset < 520
    assert beat["landmarks"]["qrs_onset"]["time_s"] == onset / 250
    assert beat["landmarks"]["qrs_onset"]["amplitudes"] == {
        "raw": None, "filtered": float(signal[onset]), "baseline": None, "bandpass": None,
    }
    for name, (a, b) in fullbeat.ENDPOINTS.items():
        assert beat["measurements"][name]["value_ms"] == pytest.approx(
            (beat["landmarks"][b]["sample_index"] - beat["landmarks"][a]["sample_index"]) * 4
        )
    assert any(e.get("decision") == "relocated" and e["sample_index"] == 500 for e in result["audit"])
    assert result["region_summary"] is None
    assert data[0] == before


@pytest.mark.parametrize(("on", "off", "reason"), [
    (480, 510, "qrs_conflicts_with_p_offset"),
    (496, 510, "qrs_conflicts_with_q_peak"),
    (490, 504, "qrs_conflicts_with_s_peak"),
    (490, 520, "qrs_conflicts_with_t_onset"),
    (500, 510, "qrs_onset_r_offset_order"),
])
def test_conflicting_proposal_retains_guarded_original_and_reason(monkeypatch, on, off, reason):
    data = fixture()
    _proposal(monkeypatch, on, off)
    result = _run(data)
    beat = result["beats"][1]
    assert beat["landmarks"]["qrs_onset"]["sample_index"] == 490
    assert beat["landmarks"]["qrs_offset"]["sample_index"] == 510
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] == 80
    assert any(e.get("sample_index") == 500 and e.get("reason") == reason
               and e.get("original_onset") == 490 and e.get("proposed_onset") == on
               for e in result["audit"])


def test_missing_baseline_measurement_is_never_revived(monkeypatch):
    data = fixture()
    data[0]["beats"][1]["measurements"]["pr_ms"].update(status="unavailable", value_ms=None,
                                                         reasons=["original_missing"])
    _proposal(monkeypatch, 491, 509)
    beat = _run(data)["beats"][1]
    assert beat["landmarks"]["qrs_onset"]["sample_index"] == 491
    assert beat["measurements"]["pr_ms"]["value_ms"] is None
    assert beat["measurements"]["pr_ms"]["reasons"] == ["original_missing"]
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] == 72
    assert beat["measurements"]["qt_ms"]["value_ms"] == (580 - 491) * 4


def test_excluded_or_nonfinite_support_remains_unavailable():
    data = fixture()
    data[3][500] = False
    with pytest.raises(ValueError, match="qualified_peak"):
        _run(data)
    data = fixture()
    signal = np.zeros(len(data[3]))
    signal[495] = np.nan
    beat = _run(data, signal)["beats"][1]
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None
    assert beat["measurements"]["qt_ms"]["value_ms"] is None


@pytest.mark.parametrize("problem", ["wrong_channel", "wrong_provenance", "cross_span"])
def test_channel_provenance_and_disconnected_spans_do_not_produce_cross_lead_values(problem):
    data = fixture()
    if problem == "wrong_channel":
        data[0]["coverage"]["channel"] = "lead-ii"
    elif problem == "wrong_provenance":
        data[0]["coverage"]["provenance"] = "unknown"
    else:
        data[2][0]["end"] = 505  # middle beat extends past half-open span
        data[0]["beats"] = data[0]["beats"][:2]
        data[1] = data[1][:2]
    beat = _run(data)["beats"][1]
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None
    assert beat["measurements"]["qt_ms"]["value_ms"] is None


def test_half_open_region_and_invalid_signal_type_fail_closed():
    data = fixture()
    data[0]["region"]["end_sample"] = 750
    with pytest.raises(ValueError, match="half_open_region"):
        _run(data)
    data = fixture()
    with pytest.raises(ValueError, match="real_numeric_signal"):
        _run(data, np.zeros(len(data[3]), dtype=complex))


def test_missing_or_invalid_timestamp_cannot_be_reused():
    data = fixture()
    data[0]["beats"][1]["landmarks"]["qrs_onset"]["time_s"] = 999
    beat = _run(data)["beats"][1]
    assert beat["landmarks"]["qrs_onset"]["sample_index"] is None
    assert beat["measurements"]["qrs_duration_ms"]["value_ms"] is None


def test_per_beat_refiner_failure_is_audited_without_erasing_baseline(monkeypatch):
    data = fixture()
    def fail(*args, **kwargs):
        raise ArithmeticError("synthetic")
    monkeypatch.setattr(fullbeat, "refine_qrs", fail)
    out = _run(data)
    assert out["beats"][1]["measurements"]["qrs_duration_ms"]["value_ms"] == 80
    assert any(e.get("reason") == "refiner_exception_ArithmeticError" for e in out["audit"])


def test_nearby_extra_r_rejected_or_falls_back_without_beat_insertion():
    data = fixture()
    data[1].append({"sample_index": 505, "span_id": "span-a", "channel": "lead-i"})
    output = _run(data)
    assert len(output["beats"]) == 3
    assert output["beats"][1]["measurements"]["qrs_duration_ms"]["value_ms"] is None


@pytest.mark.parametrize("neighbor", ["previous_t", "next_p"])
def test_candidate_cannot_cross_adjacent_beat_waveforms(monkeypatch, neighbor):
    data = fixture()
    if neighbor == "previous_t":
        previous = data[0]["beats"][0]["landmarks"]
        previous["t_offset"].update(sample_index=324, time_s=324 / 250)
        current = data[0]["beats"][1]
        current["sample_index"] = 400
        current["time_s"] = 400 / 250
        current_points = current["landmarks"]
        for name in ("p_onset", "p_peak", "p_offset"):
            current_points[name].update(sample_index=None, time_s=None, status="unavailable")
        for name, sample in (("qrs_onset", 330), ("q_peak", 380), ("r_peak", 400),
                             ("s_peak", 405), ("qrs_offset", 410),
                             ("t_onset", 432), ("t_peak", 480), ("t_offset", 528)):
            current_points[name].update(sample_index=sample, time_s=sample / 250)
        data[1][1]["sample_index"] = 400
        for metric in ("pr_ms", "p_duration_ms"):
            current["measurements"][metric].update(value_ms=None, status="unavailable",
                                                    reasons=["synthetic_missing_p"])
        current["measurements"]["qrs_duration_ms"].update(value_ms=320.0)
        current["measurements"]["qt_ms"].update(value_ms=(528 - 330) * 4.0)
        _proposal(monkeypatch, 320, 410)
        reason = "qrs_conflicts_with_previous_beat_t_offset"
    else:
        points = data[0]["beats"][2]["landmarks"]
        for name, sample in (("p_onset", 630), ("p_peak", 635), ("p_offset", 640)):
            points[name]["sample_index"] = sample
            points[name]["time_s"] = sample / 250
        for name in ("t_onset", "t_peak", "t_offset"):
            points = data[0]["beats"][1]["landmarks"][name]
            points.update(sample_index=None, time_s=None, status="unavailable")
        data[0]["beats"][1]["measurements"]["qt_ms"].update(
            value_ms=None, status="unavailable", reasons=["synthetic_missing_t"]
        )
        _proposal(monkeypatch, 490, 642)
        reason = "qrs_conflicts_with_next_beat_p_onset"
    result = _run(data)
    beat = result["beats"][1]
    expected = (330, 410) if neighbor == "previous_t" else (490, 510)
    anchor = 400 if neighbor == "previous_t" else 500
    assert (beat["landmarks"]["qrs_onset"]["sample_index"],
            beat["landmarks"]["qrs_offset"]["sample_index"]) == expected
    assert any(item.get("sample_index") == anchor and item.get("reason") == reason
               for item in result["audit"])
