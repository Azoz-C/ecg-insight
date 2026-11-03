"""Engineering checks of descriptive evidence; not clinical validation."""

import json

import numpy as np
import pytest

from app.models import QualityConfig
from app.processing.validity import timeline
from app.quality.evidence import assess_evidence


def assess(x, fs=250, states=None, start=0, end=None):
    states = np.full(len(x), "observed", dtype="U12") if states is None else states
    validity = timeline(states, states, "lead I")
    return assess_evidence(x, fs, validity, QualityConfig(), "record", "revision", start, end)


def test_low_frequency_and_dual_mains_are_descriptive_and_scale_invariant():
    fs = 250
    t = np.arange(10 * fs) / fs
    baseline = np.sin(2 * np.pi * 10 * t)
    drift = baseline + 2 * np.sin(2 * np.pi * 0.25 * t)
    clean, shifted = assess(baseline), assess(drift)
    assert (
        shifted.windows[0].sqis["baseline_wander_ratio"].value
        > clean.windows[0].sqis["baseline_wander_ratio"].value
    )
    for mains in (50, 60):
        contaminated = baseline + 0.5 * np.sin(2 * np.pi * mains * t)
        a, b = assess(contaminated), assess(contaminated * 1e-4)
        for f in (50, 60):
            assert a.windows[0].sqis[f"powerline_{f}_ratio"].value == pytest.approx(
                b.windows[0].sqis[f"powerline_{f}_ratio"].value, rel=1e-8
            )
        assert a.windows[0].sqis[f"powerline_{mains}_ratio"].value > 0.15
        assert a.qrs_usability == "unable_to_determine"
    # Similar signals are never labeled clean merely because ratios are small.
    assert clean.qrs_usability == clean.morphology_usability == "unable_to_determine"


def test_spectral_duration_and_nyquist_availability():
    x = np.sin(2 * np.pi * 10 * np.arange(400) / 100)
    short = assess(x, fs=100).windows[0]
    assert short.status == "unassessed"
    assert not short.sqis["baseline_wander_ratio"].available
    assert not short.sqis["powerline_50_ratio"].available
    x = np.sin(2 * np.pi * 10 * np.arange(600) / 100)
    low = assess(x, fs=100).windows[0]
    assert not low.sqis["powerline_50_ratio"].available
    assert not low.sqis["powerline_60_ratio"].available


def test_transient_variability_is_localized_and_not_a_motion_diagnosis():
    fs = 250
    t = np.arange(10 * fs) / fs
    control = np.sin(2 * np.pi * 10 * t)
    disturbed = control.copy()
    disturbed[4 * fs : 6 * fs] *= 10
    clean = assess(control)
    assert not [a for a in clean.artifacts if a.status == "candidate"]
    noisy = assess(disturbed)
    observations = [a for a in noisy.artifacts if a.category == "relative_variability"]
    assert len(observations) == 1
    assert (observations[0].start_sample, observations[0].end_sample) == (4 * fs, 6 * fs)
    assert observations[0].status == "descriptive" and observations[0].observed_value == pytest.approx(10)
    assert "not" in " ".join(observations[0].limitations).lower()
    scaled = assess(disturbed * 0.001)
    assert scaled.windows[0].sqis["variability_peak_ratio"].value == pytest.approx(
        noisy.windows[0].sqis["variability_peak_ratio"].value
    )


def test_qrs_like_pulse_is_not_mislabeled_as_interference():
    fs = 250
    t = np.arange(10 * fs) / fs
    # A narrow pulse on a low-amplitude periodic waveform can yield a very
    # large variability ratio without proving interference or motion.
    control = 0.001 * np.sin(2 * np.pi * 0.3 * t) + np.exp(-0.5 * ((t - 4.5) / 0.02) ** 2)
    result = assess(control)
    assert result.windows[0].sqis["variability_peak_ratio"].value > 5
    relative = [a for a in result.artifacts if a.category == "relative_variability"]
    assert len(relative) == 1 and relative[0].status == "descriptive"
    assert not any(a.status == "candidate" for a in result.artifacts)


def test_boundary_plateau_is_detected_without_bridging_exclusions():
    fs = 100
    x = np.sin(np.arange(2000) / 12)
    x[940:1060] = 5
    full = assess(x, fs=fs)
    flat = [(a.start_sample, a.end_sample) for a in full.artifacts if a.category == "flatline"]
    assert flat == [(940, 1060)]
    clipping = [a for a in full.artifacts if a.category == "clipping"]
    assert clipping and all(a.status == "candidate" and "unknown" in a.evidence for a in clipping)
    region = assess(x, fs=fs, start=950, end=1050)
    assert [(a.start_sample, a.end_sample) for a in region.artifacts if a.category == "flatline"] == [
        (950, 1050)
    ]
    left, right = assess(x, fs=fs, end=1000), assess(x, fs=fs, start=1000)
    assert [(a.start_sample, a.end_sample) for a in left.artifacts if a.category == "flatline"] == [
        (940, 1000)
    ]
    assert [(a.start_sample, a.end_sample) for a in right.artifacts if a.category == "flatline"] == [
        (1000, 1060)
    ]
    states = np.full(len(x), "observed", dtype="U12")
    states[990:1010] = "interpolated"
    gap = assess(x, fs=fs, states=states)
    assert not [a for a in gap.artifacts if a.category == "flatline"]
    assert gap.excluded_regions[0].start_sample == 990


def test_numerical_edge_cases_and_unavailable_provenance():
    x = 1e-200 * np.sin(2 * np.pi * 10 * np.arange(1000) / 100)
    underflow = assess(x, fs=100)
    assert underflow.windows[0].status == "unassessed"
    assert underflow.coverage.assessed_samples == 0
    json.dumps(underflow.model_dump(mode="json"), allow_nan=False)
    x = np.sin(np.arange(1000) / 12)
    x[10] = np.nan
    result = assess(x, fs=100)
    assert result.windows[0].status == "signal_invalid"
    json.dumps(result.model_dump(mode="json"), allow_nan=False)
    # Integer values exceeding exact float precision must not create fake
    # plateaus through rounding or overflow in integer differences.
    integers = np.full(1000, np.iinfo(np.int64).max, dtype=np.int64)
    integers[500] -= 1
    result = assess(integers, fs=100)
    assert result.windows[0].status == "unassessed"
    assert result.windows[0].reasons == ["numeric_range_unsupported"]
    json.dumps(result.model_dump(mode="json"), allow_nan=False)
