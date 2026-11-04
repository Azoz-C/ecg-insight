"""Synthetic regression for nearby competing P/T extrema."""
from copy import deepcopy

import numpy as np
import pytest
from test_priority6cr_pt import make, triangle

from research.priority6cr.pt import refine_pt
from research.priority6cr.pt_v2 import refine_pt_v2


def invoke(method, data):
    baseline, peaks, spans, observed, signal = data
    return method(baseline, qualified_peaks=peaks, qualified_spans=spans,
                  observed=observed, signal=signal)


@pytest.mark.parametrize("polarity", [1, -1])
def test_500_hz_four_sample_competitors_are_not_suppressed(polarity):
    data = make(500)
    landmarks = data[0]["beats"][1]["landmarks"]
    start = landmarks["t_onset"]["sample_index"]
    old = landmarks["t_peak"]["sample_index"]
    # Equal local extrema at 49 and 53 samples relative to T onset are only
    # 8 ms apart, so v1's 20-sample distance filter discards one contender.
    data[4][start + 49] = polarity
    data[4][start + 53] = polarity
    before = deepcopy(data[0])
    v1 = invoke(refine_pt, data)
    v2 = invoke(refine_pt_v2, data)
    assert v1["beats"][1]["landmarks"]["t_peak"]["sample_index"] in (start + 49, start + 53)
    assert v2["beats"][1]["landmarks"]["t_peak"]["sample_index"] == old
    reasons = [entry for entry in v2["audit"] if entry.get("reason") == "close_competing_extrema"]
    assert len(reasons) == 1
    assert reasons[0]["decision"] == "baseline_retained"
    assert reasons[0]["v1_proposed_sample"] in (start + 49, start + 53)
    assert "shift_samples" not in reasons[0]
    assert data[0] == before
    assert v2["region_summary"] is None


@pytest.mark.parametrize("fs", [250, 360, 500])
def test_single_extremum_still_relocates(fs):
    data = make(fs)
    target = 2 * fs + round(.23 * fs)
    triangle(data, "t", target, -1)
    out = invoke(refine_pt_v2, data)
    assert out["beats"][1]["landmarks"]["t_peak"]["sample_index"] == target


def test_smaller_nearby_extremum_is_below_research_threshold():
    data = make(500)
    start = data[0]["beats"][1]["landmarks"]["t_onset"]["sample_index"]
    data[4][start + 49] = 1
    data[4][start + 53] = .84
    out = invoke(refine_pt_v2, data)
    assert out["beats"][1]["landmarks"]["t_peak"]["sample_index"] == start + 49
    assert not any(e.get("reason") == "close_competing_extrema" for e in out["audit"])


def test_invalid_support_is_never_restored():
    data = make(500)
    start = data[0]["beats"][1]["landmarks"]["t_onset"]["sample_index"]
    data[4][start + 49] = np.nan
    assert invoke(refine_pt_v2, data)["beats"][1]["landmarks"]["t_peak"]["status"] == "unavailable"
