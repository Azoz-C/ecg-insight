"""Experimental observed-signal P/T peak relocation; not physiological validation.

The Phase 6C guard supplies conservative same-span and detected-R context. Within
an already complete P or T onset/offset pair, compare the absolute deviations
from the straight line between the endpoints.  A single dominant local extreme
can replace the old peak on the original grid; ambiguous/noisy/flat cases fall
back to the guarded baseline.  The method does not locate boundaries, infer
missing waves, diagnose morphology, or prove same-beat identity.
"""

from __future__ import annotations

import math
from copy import deepcopy

import numpy as np
from scipy.signal import find_peaks

from research.priority6c.guards import _sample, apply_guard

CANDIDATE_ID = "pt_detrended_extremum_v1"
# Engineering hypotheses, not clinical or statistically calibrated thresholds.
COMPETITION_RATIO = 0.85
NOISE_MULTIPLIER = 3.0
MIN_PEAK_SEPARATION_S = 0.04


def compare_latency_rankings(amplitudes, latencies_s, expected_s):
    """Controlled NeuroKit-style T-score probe, not a replacement delineator.

    Each candidate's normalized amplitude and latency are identical across the
    two branches. Only the signed versus absolute latency expression changes.
    A changed winner establishes a mathematical effect, not clinical accuracy.
    """
    amplitude = np.asarray(amplitudes, dtype=float)
    latency = np.asarray(latencies_s, dtype=float)
    if (
        amplitude.ndim != 1 or len(amplitude) == 0 or amplitude.shape != latency.shape
        or not np.all(np.isfinite(amplitude)) or not np.all(np.isfinite(latency))
        or np.any(amplitude < 0) or not math.isfinite(expected_s)
    ):
        raise ValueError("invalid_latency_probe_inputs")
    delta = latency - expected_s
    signed = amplitude - delta
    absolute = amplitude - np.abs(delta)
    return {"signed_index": int(np.argmax(signed)), "absolute_index": int(np.argmax(absolute)),
            "signed_scores": signed.tolist(), "absolute_scores": absolute.tolist()}


def _proposal(signal, start, end, fs):
    """Return proposed sample/reason; search only strictly between endpoints."""
    segment = signal[start : end + 1]
    if len(segment) < 5 or not np.all(np.isfinite(segment)):
        return None, "nonfinite_or_insufficient_wave_support"
    residual = segment - np.linspace(segment[0], segment[-1], len(segment))
    magnitude = np.abs(residual)
    differences = np.diff(residual)
    noise = 1.4826 * np.median(np.abs(differences - np.median(differences))) / math.sqrt(2)
    peaks, _ = find_peaks(magnitude, distance=max(1, round(MIN_PEAK_SEPARATION_S * fs)))
    if not len(peaks):
        return None, "no_local_extremum"
    ranked = sorted(peaks.tolist(), key=lambda n: (-float(magnitude[n]), n))
    best = float(magnitude[ranked[0]])
    if not math.isfinite(best) or best <= max(1e-12, NOISE_MULTIPLIER * noise):
        return None, "insufficient_signal_over_noise"
    if len(ranked) > 1 and float(magnitude[ranked[1]]) >= COMPETITION_RATIO * best:
        return None, "multiple_competing_extrema"
    proposal = start + ranked[0]
    if not start < proposal < end:
        return None, "peak_at_wave_boundary"
    return proposal, "single_dominant_extremum"


def refine_pt(baseline, *, qualified_peaks, qualified_spans, observed, signal):
    """Refine guarded P/T peaks from the original-grid qualified signal.

    The existing midpoint guard supplies conservative ownership, signal-support,
    cross-beat and interval checks; it is not a validated same-beat reference.
    Arrays must align with the unresampled original source grid. Baseline and
    input arrays are not mutated. Distinct equal-strength or nearly equal
    competing extrema abstain from relocation (retain baseline). All accepted,
    unchanged and rejected decisions are audit entries. Intervals use unchanged
    boundaries, and region summaries are withheld, so no stale summary survives.
    """
    samples = np.asarray(signal)
    if samples.ndim != 1 or not (
        np.issubdtype(samples.dtype, np.integer) or np.issubdtype(samples.dtype, np.floating)
    ):
        raise ValueError("numeric_original_grid_signal_required")
    if len(samples) != len(observed):
        raise ValueError("signal_grid_length_mismatch")
    mask = np.asarray(observed)
    if mask.ndim != 1 or mask.dtype != np.dtype(bool):
        raise ValueError("explicit_boolean_observed_mask_required")
    mask = mask & np.isfinite(samples)
    out = apply_guard(
        baseline, qualified_peaks=qualified_peaks,
        qualified_spans=qualified_spans, observed=mask,
    )
    out["candidate_id"] = CANDIDATE_ID
    fs = float(out["sampling_rate"])
    for beat in out["beats"]:
        landmarks = beat["landmarks"]
        for wave in ("p", "t"):
            onset, peak, offset = (f"{wave}_onset", f"{wave}_peak", f"{wave}_offset")
            a, old, b = (_sample(landmarks.get(k)) for k in (onset, peak, offset))
            entry = {"beat_index": beat["beat_index"], "sample_index": beat["sample_index"],
                     "field": peak, "original_sample": old, "proposed_sample": None,
                     "decision": "baseline_retained", "reason": None}
            if any(value is None for value in (a, old, b)):
                entry.update(decision="unavailable", reason="guarded_wave_unavailable")
                out["audit"].append(entry)
                continue
            candidate, reason = _proposal(samples, a, b, fs)
            entry.update(proposed_sample=candidate, reason=reason)
            if candidate is not None and candidate != old:
                point = deepcopy(landmarks[peak])
                point.update(sample_index=int(candidate), time_s=float(candidate / fs))
                # Only the provided qualified filtered array may be asserted at a
                # newly relocated sample; old amplitudes must never be reused.
                point["amplitudes"] = {"raw": None, "filtered": float(samples[candidate]),
                                       "baseline": None, "bandpass": None}
                landmarks[peak] = point
                entry.update(decision="relocated", shift_samples=int(candidate - old),
                             shift_ms=float((candidate - old) / fs * 1000))
            elif candidate == old:
                entry["decision"] = "unchanged"
            out["audit"].append(entry)
    return out
