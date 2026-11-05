"""Research-only full-beat integration of the Phase 6C-R QRS proposal.

This is a structural safety contract, not a physiological beat-identity or
measurement-accuracy qualification. The source signal stays on its own grid.
"""

from __future__ import annotations

import math
from copy import deepcopy

import numpy as np

from research.priority6c.guards import (
    ENDPOINTS,
    _metric_unavailable,
    _observed_interval,
    _sample,
    apply_guard,
)
from research.priority6cr.qrs_v2 import refine_qrs

CANDIDATE_ID = "qrs_fullbeat_slope_v1"


def _conflict(landmarks, on, r, off):
    """Return the first ordering conflict among available same-beat points."""
    if not on < r < off:
        return "qrs_onset_r_offset_order"
    bounds = (
        (("p_onset", "p_peak", "p_offset"), lambda v: v < on),
        (("q_peak",), lambda v: on <= v <= r),
        (("s_peak",), lambda v: r <= v <= off),
        (("t_onset", "t_peak", "t_offset"), lambda v: off < v),
    )
    for names, accepts in bounds:
        for name in names:
            value = _sample(landmarks.get(name))
            if value is not None and not accepts(value):
                return "qrs_conflicts_with_" + name
    return None


def _changed_point(point, sample, fs, signal):
    """Never attach amplitudes measured at the old sample to the new sample."""
    result = deepcopy(point)
    result.update(sample_index=int(sample), time_s=float(sample / fs))
    result["amplitudes"] = {"raw": None, "filtered": float(signal[sample]),
                            "baseline": None, "bandpass": None}
    return result


def _recompute_existing(beat, observed, fs, audit):
    """Recompute available metrics only; never revive an unavailable value."""
    for name, endpoints in ENDPOINTS.items():
        metric = beat["measurements"][name]
        if metric.get("status") != "complete":
            continue
        a, b = (_sample(beat["landmarks"].get(field)) for field in endpoints)
        reason = None
        if a is None or b is None or a >= b or not _observed_interval(observed, a, b):
            reason = "refined_interval_invalid_or_excluded_support"
        else:
            value = (b - a) / fs * 1000
            if not math.isfinite(value) or value <= 0:
                reason = "refined_interval_nonfinite_or_nonpositive"
        if reason:
            audit.append({"beat_index": beat["beat_index"], "sample_index": beat["sample_index"],
                          "field": name, "reason": reason, "original": deepcopy(metric)})
            beat["measurements"][name] = _metric_unavailable(metric, endpoints, reason)
        else:
            metric["value_ms"] = float(value)
            metric["endpoints"] = list(endpoints)


def refine_fullbeat(baseline, *, qualified_peaks, qualified_spans, observed, signal):
    """Integrate conservative QRS pairs while preserving full-beat contracts.

    Phase 6C guard first validates source/lead, span, R, original time grid,
    interval support, P/T ownership and missingness. A candidate that conflicts
    with any available P/Q/S/T point retains the guarded baseline pair. The
    guard itself cannot prove physiological ownership, particularly after a
    missed R, and may censor legitimate unusual morphology. This function never
    mutates inputs or revives missing values and withholds region summaries.
    All original/proposed coordinates and decisions stay in an in-memory audit.
    """
    waveform = np.asarray(signal)
    mask = np.asarray(observed)
    if waveform.ndim != 1 or waveform.dtype.kind not in "iuf":
        raise ValueError("real_numeric_signal_required")
    if mask.ndim != 1 or mask.dtype != np.dtype(bool) or len(mask) != len(waveform):
        raise ValueError("aligned_boolean_observed_mask_required")
    mask = mask & np.isfinite(waveform)
    guarded = apply_guard(baseline, qualified_peaks=qualified_peaks,
                          qualified_spans=qualified_spans, observed=mask)
    guarded["candidate_id"] = CANDIDATE_ID
    fs = guarded["sampling_rate"]
    spans = {s["id"]: s for s in qualified_spans}
    grouped = {}
    for peak in qualified_peaks:
        grouped.setdefault(peak["span_id"], []).append(int(peak["sample_index"]))
    beats_by_span = {}
    for candidate_beat in guarded["beats"]:
        beats_by_span.setdefault(candidate_beat["span_id"], []).append(candidate_beat)
    for span_beats in beats_by_span.values():
        span_beats.sort(key=lambda item: item["sample_index"])
    for beat in guarded["beats"]:
        landmarks = beat["landmarks"]
        r = int(beat["sample_index"])
        on, off = (_sample(landmarks.get(name)) for name in ("qrs_onset", "qrs_offset"))
        entry = {"beat_index": beat["beat_index"], "sample_index": r, "field": "qrs_pair",
                 "original_onset": on, "original_offset": off, "proposed_onset": None,
                 "proposed_offset": None, "decision": "unavailable", "reason": None}
        if on is None or off is None:
            entry["reason"] = "guarded_qrs_unavailable"
            guarded["audit"].append(entry)
            continue
        span = spans[beat["span_id"]]
        span_beats = beats_by_span[beat["span_id"]]
        beat_position = span_beats.index(beat)
        previous = span_beats[beat_position - 1] if beat_position else None
        following = span_beats[beat_position + 1] if beat_position + 1 < len(span_beats) else None
        try:
            proposed = refine_qrs(
                waveform, fs, r, on, off, span=(span["start"], span["end"]), observed=mask,
                neighboring_rs=[p for p in grouped[beat["span_id"]] if p != r],
            )
        except Exception as exc:  # noqa: BLE001 - preserve guarded output and report failure
            entry.update(decision="baseline_retained", reason="refiner_exception_" + type(exc).__name__)
            guarded["audit"].append(entry)
            continue
        p_on, p_off = proposed["onset"], proposed["offset"]
        entry.update(proposed_onset=p_on, proposed_offset=p_off)
        conflict = _conflict(landmarks, p_on, r, p_off)
        if conflict is None and previous is not None:
            for field in ("t_onset", "t_peak", "t_offset"):
                previous_t = _sample(previous["landmarks"].get(field))
                if previous_t is not None and p_on <= previous_t:
                    conflict = "qrs_conflicts_with_previous_beat_" + field
                    break
        if conflict is None and following is not None:
            for field in ("p_onset", "p_peak", "p_offset"):
                next_p = _sample(following["landmarks"].get(field))
                if next_p is not None and p_off >= next_p:
                    conflict = "qrs_conflicts_with_next_beat_" + field
                    break
        if conflict is not None:
            entry.update(decision="baseline_retained", reason=conflict)
        elif (p_on, p_off) == (on, off):
            entry.update(decision="baseline_retained", reason=proposed["audit"]["decision"])
        else:
            landmarks["qrs_onset"] = _changed_point(landmarks["qrs_onset"], p_on, fs, waveform)
            landmarks["qrs_offset"] = _changed_point(landmarks["qrs_offset"], p_off, fs, waveform)
            entry.update(decision="relocated", reason="qrs_pair_and_fullbeat_order_accepted")
            _recompute_existing(beat, mask, fs, guarded["audit"])
        guarded["audit"].append(entry)
    guarded["region_summary"] = None
    guarded["summary_reason"] = "research_fullbeat_summary_not_computed"
    return guarded
