"""Research-only high-slope uncertainty flag for a proposed QRS-to-T context.

This heuristic is not an R detector: noise, paced complexes, steep T waves or
other morphology can trigger it, while an unobserved low-slope beat can escape.
It neither inserts an R nor establishes same-beat association. The exploratory
threshold is uncalibrated and no clinical inference is intended.
"""

from __future__ import annotations

import math

import numpy as np

CANDIDATE_ID = "intervening_slope_diagnostic_v1"
# Engineering hypothesis, fixed before the comparison; not a physiological cut-off.
RELATIVE_SLOPE_THRESHOLD = 0.55
EDGE_GUARD_SECONDS = 0.012


def _integer(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))


def _unavailable(reason):
    return {"candidate_id": CANDIDATE_ID, "state": "unavailable", "reason": reason,
            "activity_sample": None, "relative_slope": None}


def diagnose_intervening_activity(signal, *, fs, span_start, span_end, observed, r_sample,
                                  qrs_onset, qrs_offset, t_offset, detected_r):
    """Flag relatively steep activity between QRS offset and proposed T offset.

    All coordinates are original source indices, with a half-open qualified
    span; ``observed`` must explicitly exclude interpolated/unknown samples.
    The complete QRS-to-T support is checked, and every qualified R in the span
    must be supplied. The derivative is compared to the anchored QRS maximum
    derivative, leaving a 12-ms edge exclusion after offset and before T offset.
    A flagged wave is merely *uncertain*, and no input is changed. This check is
    deliberately not fused with Phase 6C guards or a production output.
    """
    if isinstance(fs, (bool, np.bool_)) or not isinstance(fs, (int, float)) or not math.isfinite(fs) or fs <= 0:
        return _unavailable("invalid_sampling_rate")
    arr = np.asarray(signal)
    mask = np.asarray(observed)
    if arr.ndim != 1 or not np.issubdtype(arr.dtype, np.number) or np.iscomplexobj(arr):
        return _unavailable("invalid_signal")
    if mask.ndim != 1 or mask.dtype != np.dtype(bool) or len(mask) != len(arr):
        return _unavailable("invalid_observed_mask")
    indices = (span_start, span_end, r_sample, qrs_onset, qrs_offset, t_offset)
    if not all(_integer(value) for value in indices):
        return _unavailable("invalid_sample_index")
    lo, hi, r, on, off, end = map(int, indices)
    if not (0 <= lo <= on <= r <= off < end < hi <= len(arr)):
        return _unavailable("invalid_order_or_span")
    if on == off:
        return _unavailable("invalid_qrs_support")
    if not mask[on : end + 1].all() or not np.isfinite(arr[on : end + 1]).all():
        return _unavailable("invalid_or_nonfinite_support")
    try:
        peaks = list(detected_r)
    except TypeError:
        return _unavailable("invalid_detected_r")
    if any(not _integer(p) or not lo <= p < hi or not mask[p] or not np.isfinite(arr[p]) for p in peaks):
        return _unavailable("invalid_detected_r")
    if len(set(peaks)) != len(peaks) or r not in peaks:
        return _unavailable("missing_or_duplicate_anchor")
    intervening = sorted(int(p) for p in peaks if off < p < end)
    if intervening:
        return {"candidate_id": CANDIDATE_ID, "state": "suspicious_intervening_activity",
                "reason": "qualified_r_between_qrs_and_t_offset", "activity_sample": intervening[0],
                "relative_slope": None}
    qrs_diff = np.abs(np.diff(arr[on : off + 1].astype(float)))
    reference = float(np.max(qrs_diff))
    if not math.isfinite(reference) or reference <= 0:
        return _unavailable("flat_or_unusable_qrs_reference")
    margin = max(1, round(float(fs) * EDGE_GUARD_SECONDS))
    start, stop = off + margin, end - margin
    if stop <= start:
        return _unavailable("insufficient_intervening_context")
    differences = np.abs(np.diff(arr[start : stop + 1].astype(float)))
    relative = float(np.max(differences) / reference)
    if not math.isfinite(relative):
        return _unavailable("nonfinite_relative_slope")
    peak = start + int(np.argmax(differences)) + 1
    suspicious = relative >= RELATIVE_SLOPE_THRESHOLD
    return {"candidate_id": CANDIDATE_ID,
            "state": "suspicious_intervening_activity" if suspicious else "no_high_slope_activity",
            "reason": "relative_slope_exceeds_threshold" if suspicious else "no_high_slope_activity_found",
            "activity_sample": peak, "relative_slope": relative}
