"""Synthetic waveform tests, not physiological validation."""
from copy import deepcopy

import numpy as np
import pytest
from test_priority6c_guards import fixture

from research.priority6cr.pt import compare_latency_rankings, refine_pt


def make(fs=250):
    return [*fixture(fs), np.zeros(4*fs+1)]


def run(f):
    a,b,c,d,s = f
    return refine_pt(a, qualified_peaks=b, qualified_spans=c, observed=d, signal=s)


def triangle(f, wave, target, amplitude):
    m = f[0]["beats"][1]["landmarks"]
    a,b = (m[wave+"_"+x]["sample_index"] for x in ("onset", "offset"))
    f[4][a:b+1] = np.interp(np.arange(a,b+1), [a,target,b], [0,amplitude,0])


@pytest.mark.parametrize("fs", [250, 360, 500])
@pytest.mark.parametrize("amplitude", [1.0, -1.0, 0.001])
def test_peak_relocation_in_positive_negative_and_low_amplitude_wave(fs, amplitude):
    f=make(fs)
    before=deepcopy(f[0])
    p=2*fs-round(.145*fs)
    t=2*fs+round(.23*fs)
    triangle(f,"p",p,amplitude)
    triangle(f,"t",t,-amplitude)
    out=run(f)
    landmarks=out["beats"][1]["landmarks"]
    assert landmarks["p_peak"]["sample_index"] == p
    assert landmarks["t_peak"]["sample_index"] == t
    assert landmarks["p_peak"]["time_s"] == p/fs
    assert landmarks["p_peak"]["amplitudes"]["raw"] is None
    assert landmarks["p_peak"]["amplitudes"]["filtered"] == pytest.approx(amplitude)
    assert out["beats"][1]["measurements"] == before["beats"][1]["measurements"]
    assert out["region_summary"] is None
    assert f[0] == before
    assert sum(e.get("decision") == "relocated" for e in out["audit"]) == 2


def test_biphasic_equal_competing_peaks_fall_back():
    f=make(500)
    m=f[0]["beats"][1]["landmarks"]
    a,b=(m["t_"+k]["sample_index"] for k in ("onset","offset"))
    f[4][a:b+1]=np.interp(np.arange(a,b+1), [a,a+30,a+55,a+80,b], [0,1,0,-1,0])
    out=run(f)
    assert out["beats"][1]["landmarks"]["t_peak"]["sample_index"] == m["t_peak"]["sample_index"]
    assert any(e.get("reason") == "multiple_competing_extrema" and e.get("field") == "t_peak" for e in out["audit"])


def test_absent_flat_wave_falls_back():
    out=run(make())
    assert any(e.get("reason") == "no_local_extremum" for e in out["audit"])
    assert not any(e.get("decision") == "relocated" for e in out["audit"])


def test_invalid_or_nonfinite_support_never_relocates():
    f=make()
    target=500-round(.145*250)
    triangle(f,"p",target,1)
    f[3][target]=False
    assert run(f)["beats"][1]["landmarks"]["p_peak"]["status"] == "unavailable"
    f[3][target]=True
    f[4][target]=np.nan
    out=run(f)
    assert out["beats"][1]["landmarks"]["p_peak"]["status"] == "unavailable"
    assert any(e.get("reason") == "wave_crosses_excluded_signal" for e in out["audit"])


def test_neighbor_and_ownership_not_bypassed():
    f=make()
    r=f[0]["beats"][1]["sample_index"]
    f[1].append({"sample_index": r+25, "span_id": "span-a", "channel": "lead-i"})
    triangle(f,"t",r+round(.23*250),1)
    out=run(f)
    assert out["beats"][1]["landmarks"]["t_peak"]["status"] == "unavailable"
    assert out["beats"][0]["landmarks"]["p_peak"]["status"] == "unavailable"
    assert out["beats"][-1]["landmarks"]["t_peak"]["status"] == "unavailable"


def test_channel_mismatch_and_unaligned_signal_rejected():
    f=make()
    f[2][0]["channel"]="II"
    with pytest.raises(ValueError, match="nonqualified_span"):
        run(f)
    f=make()
    f[4]=f[4][:-1]
    with pytest.raises(ValueError, match="length_mismatch"):
        run(f)


def test_controlled_latency_probe_changes_only_the_penalty_expression():
    # Equal amplitudes: a candidate 100 ms early outranks the expected-time
    # candidate under the signed term, but not the absolute-deviation term.
    result = compare_latency_rankings([0.2, 0.2], [0.15, 0.25], 0.25)
    assert result["signed_index"] == 0
    assert result["absolute_index"] == 1
    assert result["signed_scores"] == pytest.approx([0.3, 0.2])
    assert result["absolute_scores"] == pytest.approx([0.1, 0.2])
    with pytest.raises(ValueError, match="invalid_latency_probe_inputs"):
        compare_latency_rankings([float("nan")], [0.2], 0.25)
