"""Known synthetic activity is an engineering test, not clinical evidence."""

import numpy as np
import pytest
from test_priority6c_guards import fixture, point, run

from research.priority6cr.association import diagnose_intervening_activity


def _args(fs=250):
    signal = np.zeros(5 * fs + 1)
    r = 2 * fs
    # Bipolar triangular QRS gives a nonzero measured slope on the original grid.
    signal[r - 2:r + 3] = [0, -0.5, 1.0, -0.5, 0]
    return signal, {"fs": fs, "span_start": 0, "span_end": len(signal),
                    "observed": np.ones(len(signal), dtype=bool), "r_sample": r,
                    "qrs_onset": r - round(0.04 * fs), "qrs_offset": r + round(0.04 * fs),
                    "t_offset": r + round(0.8 * fs), "detected_r": [fs, r, 4 * fs]}


@pytest.mark.parametrize("fs", [250, 360, 500])
def test_intervening_steep_complex_flagged_without_inserting_a_peak(fs):
    signal, args = _args(fs)
    hidden = args["r_sample"] + round(0.4 * fs)
    signal[hidden - 2:hidden + 3] = [0, -0.5, 1.0, -0.5, 0]
    before = signal.copy()
    detected = list(args["detected_r"])
    out = diagnose_intervening_activity(signal, **args)
    assert out["state"] == "suspicious_intervening_activity"
    assert out["reason"] == "relative_slope_exceeds_threshold"
    assert abs(out["activity_sample"] - hidden) <= 1
    assert args["detected_r"] == detected and np.array_equal(signal, before)


def test_phase6c_missed_r_counterexample_receives_uncertainty_flag():
    # Same extended T offset and detected peaks as the documented midpoint
    # counterexample, plus an explicitly constructed steep intervening event.
    data = fixture()
    data[1] = [data[1][0], data[1][1], {"sample_index": 1000, "span_id": "span-a", "channel": "lead-i"}]
    data[0]["beats"] = data[0]["beats"][:2]
    data[0]["beats"][1]["landmarks"]["t_offset"] = point(700)
    onset = data[0]["beats"][1]["landmarks"]["qrs_onset"]["sample_index"]
    data[0]["beats"][1]["measurements"]["qt_ms"]["value_ms"] = (700 - onset) / 250 * 1000
    assert run(data)["beats"][1]["measurements"]["qt_ms"]["status"] == "complete"
    signal, args = _args()
    signal[608:613] = [0, -0.5, 1, -0.5, 0]
    out = diagnose_intervening_activity(signal, **args)
    assert out["state"] == "suspicious_intervening_activity"


def test_steep_valid_t_morphology_can_trigger_false_uncertainty():
    signal, args = _args()
    # Here the sharp event is defined by the fixture as a valid T wave, not a beat.
    signal[630:635] = [0, 0.5, -1, 0.5, 0]
    assert diagnose_intervening_activity(signal, **args)["state"] == "suspicious_intervening_activity"


def test_low_slope_missed_beat_can_escape():
    signal, args = _args()
    signal[610:615] = [0, -0.1, 0.2, -0.1, 0]
    assert diagnose_intervening_activity(signal, **args)["state"] == "no_high_slope_activity"


def test_extra_detected_r_is_reported_without_replacing_beat_sequence():
    signal, args = _args()
    args["detected_r"].append(600)
    out = diagnose_intervening_activity(signal, **args)
    assert out["reason"] == "qualified_r_between_qrs_and_t_offset"
    assert out["activity_sample"] == 600


@pytest.mark.parametrize("problem", ["gap", "nonfinite", "bad_span", "unknown_mask", "flat", "bad_index"])
def test_invalid_context_is_unavailable(problem):
    signal, args = _args()
    if problem == "gap":
        args["observed"][600] = False
    elif problem == "nonfinite":
        signal[600] = np.nan
    elif problem == "bad_span":
        args["span_end"] = 650
    elif problem == "unknown_mask":
        args["observed"] = np.ones(len(signal), dtype=int)
    elif problem == "flat":
        signal[:] = 0
    else:
        args["t_offset"] = 700.0
    assert diagnose_intervening_activity(signal, **args)["state"] == "unavailable"


def test_half_open_span_and_cropped_source_coordinates():
    signal, args = _args()
    args["span_start"] = 200
    args["span_end"] = 800
    args["detected_r"] = [250, 500, 750]
    assert diagnose_intervening_activity(signal, **args)["state"] == "no_high_slope_activity"
    args["span_end"] = args["t_offset"]
    assert diagnose_intervening_activity(signal, **args)["reason"] == "invalid_order_or_span"
