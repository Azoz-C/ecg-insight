"""Original-grid, slope-envelope QRS refinement for exploratory research only.

This is a deliberately simple hypothesis, not a validated detector.  It never
inserts R peaks, calls filtering, bridges invalid samples, or mutates inputs.
"""

from __future__ import annotations

import math

import numpy as np


def refine_qrs(signal, fs, r, onset, offset, *, span, observed, neighboring_rs=()):
    """Propose boundaries using a smoothed absolute derivative envelope.

    ``signal`` and ``observed`` are on the original source grid. ``span`` is a
    half-open qualified span. Endpoints and all neighboring R positions are
    absolute sample indices, from the same lead. The caller is responsible for
    proving the span and R positions came from the qualified production path.

    Within 40 ms around each baseline boundary, search for the first/last
    slope-envelope sample exceeding max(12% of peak slope, 3 times median edge
    slope). The 8-ms envelope is a research parameter. Fallback retains the
    baseline; these exploratory thresholds carry no clinical interpretation.
    """
    if isinstance(fs, bool) or not isinstance(fs, (int, float)) or not math.isfinite(fs) or fs <= 0:
        raise ValueError("invalid_sampling_rate")
    x = np.asarray(signal)
    mask = np.asarray(observed)
    if x.ndim != 1 or mask.ndim != 1 or mask.dtype != np.dtype(bool) or len(x) != len(mask):
        raise ValueError("invalid_signal_or_observed_mask")
    if not isinstance(span, (tuple, list)) or len(span) != 2:
        raise ValueError("invalid_span")
    start, end = span
    if any(type(v) is not int for v in (start, end, r, onset, offset)):
        raise ValueError("integer_source_indices_required")
    if not (0 <= start <= onset < r < offset < end <= len(x)):
        raise ValueError("invalid_beat_order_or_span")
    neighbors = tuple(neighboring_rs)
    if any(type(v) is not int or not 0 <= v < len(x) or v == r for v in neighbors):
        raise ValueError("invalid_neighboring_r")
    if len(set(neighbors)) != len(neighbors):
        raise ValueError("duplicate_neighboring_r")
    if any(onset <= v <= offset for v in neighbors):
        raise ValueError("qrs_crosses_neighboring_r")
    try:
        original_support = np.asarray(x[onset : offset + 1], dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid_original_qrs_support") from exc
    if not np.all(mask[onset : offset + 1]) or not np.all(np.isfinite(original_support)):
        raise ValueError("invalid_original_qrs_support")
    width = max(1, round(0.008 * fs))
    margin = max(1, round(0.040 * fs))
    # Full support must be observed and finite, including edge/noise context.
    lo, hi = onset - margin, offset + margin + 1
    result = {
        "onset": onset,
        "offset": offset,
        "onset_reason": "baseline_fallback",
        "offset_reason": "baseline_fallback",
        "audit": {"original_onset": onset, "original_offset": offset, "r": r},
    }

    def fallback(reason):
        result["onset_reason"] = reason
        result["offset_reason"] = reason
        result["audit"]["decision"] = reason
        return result

    if lo < start or hi > end:
        return fallback("insufficient_qualified_span_context")
    if any(lo <= peak < hi for peak in neighbors):
        return fallback("neighboring_r_in_search_context")
    try:
        segment = np.asarray(x[lo:hi], dtype=float)
    except (TypeError, ValueError):
        return fallback("nonnumeric_signal")
    if not np.all(mask[lo:hi]) or not np.all(np.isfinite(segment)):
        return fallback("invalid_signal_support")
    derivative = np.abs(np.diff(segment))
    if len(derivative) < max(2, width):
        return fallback("insufficient_signal_context")
    # Explicit same-size convolution avoids accidental coordinate resampling.
    envelope = np.convolve(derivative, np.ones(width) / width, mode="same")
    peak = float(np.max(envelope))
    if not math.isfinite(peak) or peak <= np.finfo(float).eps:
        return fallback("flat_or_nonfinite_slope")
    edge_n = max(1, min(margin // 2, len(envelope) // 4))
    noise = float(np.median(np.concatenate((envelope[:edge_n], envelope[-edge_n:]))))
    threshold = max(0.12 * peak, 3.0 * noise)
    if not math.isfinite(threshold) or threshold >= 0.8 * peak:
        return fallback("ambiguous_slope_noise")
    active = np.flatnonzero(envelope >= threshold)
    if len(active) < 2:
        return fallback("insufficient_slope_evidence")
    proposed_onset = lo + int(active[0])
    proposed_offset = lo + int(active[-1]) + 1
    result["audit"].update({"proposed_onset": proposed_onset, "proposed_offset": proposed_offset})
    # Both endpoints are accepted as one pair: never synthesize an invalid QRS.
    if not (start <= proposed_onset < r < proposed_offset < end):
        return fallback("proposal_order_or_span_conflict")
    if abs(proposed_onset - onset) > margin or abs(proposed_offset - offset) > margin:
        return fallback("proposal_exceeds_search_limit")
    if any(proposed_onset <= peak <= proposed_offset for peak in neighbors):
        return fallback("proposal_crosses_neighboring_r")
    result.update({
        "onset": proposed_onset,
        "offset": proposed_offset,
        "onset_reason": "slope_envelope_refined" if proposed_onset != onset else "slope_envelope_unchanged",
        "offset_reason": "slope_envelope_refined" if proposed_offset != offset else "slope_envelope_unchanged",
    })
    result["audit"]["decision"] = "accepted_slope_envelope_pair"
    return result
