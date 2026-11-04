"""Research-only post-processing guard for existing experimental landmarks.

This module does not detect ECG waves, replace peaks or establish a physiological
association. Midpoint ownership is an intentionally conservative engineering
hypothesis; it may reject real waves and cannot detect a missed R peak.
"""

from __future__ import annotations

import math
from collections import defaultdict
from copy import deepcopy
from itertools import pairwise

import numpy as np

CANDIDATE_ID = "rr_midpoint_guard_v1"
P_WAVE = ("p_onset", "p_peak", "p_offset")
T_WAVE = ("t_onset", "t_peak", "t_offset")
QRS = ("qrs_onset", "qrs_offset")
LANDMARKS = (*P_WAVE, "qrs_onset", "q_peak", "r_peak", "s_peak", "qrs_offset", *T_WAVE)
ENDPOINTS = {
    "pr_ms": ("p_onset", "qrs_onset"),
    "qrs_duration_ms": QRS,
    "qt_ms": ("qrs_onset", "t_offset"),
    "p_duration_ms": ("p_onset", "p_offset"),
}


def _integer(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))


def _sample(point):
    if not isinstance(point, dict) or point.get("status") != "complete":
        return None
    value = point.get("sample_index")
    return int(value) if _integer(value) else None


def _unavailable(point, reason):
    """Return a new unavailable point, never retaining a usable amplitude."""
    result = deepcopy(point) if isinstance(point, dict) else {}
    result.update(sample_index=None, time_s=None, status="unavailable", reason=reason)
    result["amplitudes"] = {key: None for key in ("raw", "filtered", "baseline", "bandpass")}
    return result


def _metric_unavailable(metric, endpoints, reason):
    result = deepcopy(metric) if isinstance(metric, dict) else {}
    result.update(value_ms=None, status="unavailable", reasons=[reason], endpoints=list(endpoints))
    return result


def _in_span(index, span):
    return span["start"] <= index < span["end"]


def _observed_interval(mask, a, b):
    return 0 <= min(a, b) <= max(a, b) < len(mask) and bool(mask[min(a, b) : max(a, b) + 1].all())


def _point_time_valid(point, fs):
    sample = _sample(point)
    value = point.get("time_s") if isinstance(point, dict) else None
    if sample is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    expected = sample / fs
    return math.isfinite(value) and math.isfinite(expected) and math.isclose(
        value, expected, rel_tol=1e-12, abs_tol=1e-12
    )


def _reject_points(landmarks, names, reason, audit, beat_index, r):
    for name in names:
        point = landmarks.get(name)
        if isinstance(point, dict) and point.get("status") == "complete":
            audit.append({"beat_index": beat_index, "sample_index": r,
                          "field": name, "reason": reason, "original": deepcopy(point)})
            landmarks[name] = _unavailable(point, reason)


def _validate_context(baseline, qualified_peaks, qualified_spans, observed):
    """Validate provenance-bearing context; no rounding or resampling."""
    if not isinstance(baseline, dict):
        raise TypeError("baseline_result_required")
    fs = baseline.get("sampling_rate")
    if isinstance(fs, bool) or not isinstance(fs, (int, float)) or not math.isfinite(fs) or fs <= 0:
        raise ValueError("invalid_sampling_rate")
    channel = baseline.get("channel")
    if not isinstance(channel, str) or not channel:
        raise ValueError("source_channel_required")
    mask = np.asarray(observed)
    if mask.ndim != 1 or mask.dtype != np.dtype(bool):
        raise ValueError("explicit_boolean_observed_mask_required")
    spans = {}
    for original in qualified_spans:
        span = dict(original)
        sid, start, end = span.get("id"), span.get("start"), span.get("end")
        if (
            not isinstance(sid, str) or not sid or sid in spans
            or span.get("channel") != channel or span.get("status") != "complete"
            or not _integer(start) or not _integer(end) or not 0 <= start < end <= len(mask)
        ):
            raise ValueError("invalid_or_nonqualified_span")
        spans[sid] = {"start": int(start), "end": int(end)}
    ordered = sorted(spans.values(), key=lambda s: s["start"])
    if any(a["end"] > b["start"] for a, b in pairwise(ordered)):
        raise ValueError("overlapping_qualified_spans")
    peaks_by_span = defaultdict(list)
    seen_peaks = set()
    for peak in qualified_peaks:
        sid, value = peak.get("span_id"), peak.get("sample_index")
        if (
            sid not in spans or peak.get("channel") != channel or not _integer(value)
            or not _in_span(int(value), spans[sid]) or not mask[int(value)] or int(value) in seen_peaks
        ):
            raise ValueError("invalid_or_conflicting_qualified_peak")
        value = int(value)
        peaks_by_span[sid].append(value)
        seen_peaks.add(value)
    for values in peaks_by_span.values():
        values.sort()
    return float(fs), channel, mask, spans, peaks_by_span


def apply_guard(baseline, *, qualified_peaks, qualified_spans, observed):
    """Abstain on ambiguous baseline points using original-grid qualified context.

    ``observed`` must be a boolean array on the original sample grid: true only
    for source-observed, non-interpolated samples with finite qualified signal.
    The caller must supply *all* qualified peaks, not only the requested region.
    The midpoint is defined between adjacent detected R peaks of the same span;
    an undetected beat can still exist inside that context. Peak detection,
    P/T physiology and measurement accuracy are not qualified by this guard.

    Input is never mutated. A point or metric made unavailable is retained in
    ``audit`` with its original value and reason. Region aggregates are withheld
    rather than reusing stale baseline medians after selective abstention.
    """
    fs, channel, mask, spans, by_span = _validate_context(
        baseline, qualified_peaks, qualified_spans, observed
    )
    beats = deepcopy(baseline.get("beats", []))
    coverage = baseline.get("coverage", {})
    provenance_ok = coverage.get("provenance") == "source"
    coverage_channel_ok = coverage.get("channel") == channel
    audit = []
    beat_samples = [b.get("sample_index") for b in beats]
    if any(not _integer(sample) for sample in beat_samples) or len(set(beat_samples)) != len(beat_samples):
        raise ValueError("invalid_or_duplicate_baseline_beat")
    region = baseline.get("region", {})
    lo, hi = region.get("start_sample"), region.get("end_sample")
    if not _integer(lo) or not _integer(hi) or not 0 <= lo <= hi <= len(mask):
        raise ValueError("invalid_half_open_region")
    if any(not lo <= sample < hi for sample in beat_samples):
        raise ValueError("baseline_beat_outside_half_open_region")

    # Detect reuse before modifying any values, including reuse across wave types.
    candidates = defaultdict(set)
    for i, beat in enumerate(beats):
        for group, names in (("p", P_WAVE), ("t", T_WAVE)):
            landmarks = beat.get("landmarks", {})
            if not isinstance(landmarks, dict):
                continue
            for name in names:
                value = _sample(landmarks.get(name))
                if value is not None:
                    candidates[value].add((i, group))
    conflicts = {item for values in candidates.values() if len(values) > 1 for item in values}

    for i, beat in enumerate(beats):
        landmarks = beat.get("landmarks")
        if not isinstance(landmarks, dict):
            audit.append({"beat_index": beat.get("beat_index"), "sample_index": beat["sample_index"],
                          "field": "landmarks", "reason": "invalid_landmark_collection",
                          "original": deepcopy(landmarks)})
            landmarks = beat["landmarks"] = {}
        metrics = beat.get("measurements")
        if not isinstance(metrics, dict):
            audit.append({"beat_index": beat.get("beat_index"), "sample_index": beat["sample_index"],
                          "field": "measurements", "reason": "invalid_measurement_collection",
                          "original": deepcopy(metrics)})
            metrics = beat["measurements"] = {}
        r = int(beat["sample_index"])
        sid = beat.get("span_id")
        span = spans.get(sid)
        # Do not leak numeric coordinates/amplitudes in a supposedly unavailable
        # landmark, even when the upstream result itself is malformed. Preserve
        # its original in the research audit instead of treating it as evidence.
        for name in LANDMARKS:
            point = landmarks.get(name)
            if not isinstance(point, dict):
                reason = "missing_or_invalid_landmark"
            elif point.get("status") != "complete":
                amplitudes = point.get("amplitudes")
                if (point.get("status") != "unavailable" or point.get("sample_index") is not None
                    or point.get("time_s") is not None or not isinstance(amplitudes, dict)
                    or any(value is not None for value in amplitudes.values())):
                    reason = "malformed_unavailable_landmark"
                else:
                    continue
            else:
                continue
            audit.append({"beat_index": beat.get("beat_index"), "sample_index": r,
                          "field": name, "reason": reason, "original": deepcopy(point)})
            landmarks[name] = _unavailable(point, reason)
        for name, point in tuple(landmarks.items()):
            if isinstance(point, dict) and point.get("status") == "complete" and not _point_time_valid(point, fs):
                _reject_points(landmarks, (name,), "point_time_mapping_invalid",
                               audit, beat.get("beat_index"), r)
        valid_peak = span is not None and r in by_span[sid] and _sample(landmarks.get("r_peak")) == r
        reason_context = None
        if not provenance_ok:
            reason_context = "source_validity_provenance_unavailable"
        elif not coverage_channel_ok:
            reason_context = "source_validity_channel_mismatch"
        elif not valid_peak:
            reason_context = "qualified_r_peak_or_span_unavailable"

        if reason_context:
            _reject_points(landmarks, (*P_WAVE, *QRS, "q_peak", "r_peak", "s_peak", *T_WAVE),
                           reason_context, audit, beat.get("beat_index"), r)
        else:
            # Existing QRS boundary must surround R and retain same-span observed support.
            q_on = _sample(landmarks.get("qrs_onset"))
            q_off = _sample(landmarks.get("qrs_offset"))
            qrs_reason = None
            if q_on is None or q_off is None:
                qrs_reason = "qrs_boundary_unavailable"
            elif not (_in_span(q_on, span) and _in_span(q_off, span) and q_on <= r <= q_off and q_on < q_off):
                qrs_reason = "qrs_boundary_order_or_span_invalid"
            elif not _observed_interval(mask, q_on, q_off):
                qrs_reason = "qrs_crosses_excluded_signal"
            elif any(q_on <= other <= q_off for other in by_span[sid] if other != r):
                qrs_reason = "unexpected_qualified_r_inside_qrs"
            if qrs_reason:
                _reject_points(landmarks, (*QRS, "q_peak", "s_peak"), qrs_reason,
                               audit, beat.get("beat_index"), r)
            else:
                for name in ("q_peak", "s_peak"):
                    candidate = landmarks.get(name)
                    sample = _sample(candidate)
                    if isinstance(candidate, dict) and candidate.get("status") == "complete" and (
                        sample is None or not _in_span(sample, span)
                        or not (q_on <= sample <= r if name == "q_peak" else r <= sample <= q_off)
                        or not _observed_interval(mask, sample, r)
                    ):
                        _reject_points(landmarks, (name,), "q_or_s_peak_outside_qrs_support",
                                       audit, beat.get("beat_index"), r)

            peaks = by_span[sid]
            pos = peaks.index(r)
            prev_r = peaks[pos - 1] if pos else None
            next_r = peaks[pos + 1] if pos + 1 < len(peaks) else None
            for group, names, neighbor in (("p", P_WAVE, prev_r), ("t", T_WAVE, next_r)):
                points = [_sample(landmarks.get(name)) for name in names]
                reason = None
                if (i, group) in conflicts:
                    reason = "candidate_reused_across_waves"
                elif neighbor is None:
                    reason = "neighboring_qualified_r_unavailable"
                elif any(point is None for point in points):
                    reason = "incomplete_wave_landmarks"
                elif not all(_in_span(point, span) for point in points):
                    reason = "wave_outside_qualified_span"
                elif not points[0] < points[1] < points[2]:
                    reason = "wave_landmark_order_invalid"
                elif qrs_reason:
                    reason = "wave_qrs_context_unavailable"
                elif group == "p" and not (2 * points[0] > neighbor + r and points[2] < q_on):
                    reason = "p_outside_rr_midpoint_ownership"
                elif group == "t" and not (points[0] > q_off and 2 * points[2] < r + neighbor):
                    reason = "t_outside_rr_midpoint_ownership"
                elif not _observed_interval(mask, points[0], points[2]):
                    reason = "wave_crosses_excluded_signal"
                elif not _observed_interval(mask, points[0] if group == "p" else q_on,
                                             q_on if group == "p" else points[2]):
                    reason = "measurement_crosses_excluded_signal"
                if reason:
                    _reject_points(landmarks, names, reason, audit, beat.get("beat_index"), r)

        # Never fabricate a value: preserve only original complete finite metrics
        # whose endpoints remain complete, ordered, same span and fully observed.
        for name, endpoints in ENDPOINTS.items():
            metric = metrics.get(name)
            if not isinstance(metric, dict):
                reason = "missing_or_invalid_measurement"
                audit.append({"beat_index": beat.get("beat_index"), "sample_index": r,
                              "field": name, "reason": reason, "original": deepcopy(metric)})
                metrics[name] = _metric_unavailable(metric, endpoints, reason)
                continue
            if metric.get("status") != "complete":
                if (metric.get("value_ms") is not None or metric.get("status") != "unavailable"
                    or metric.get("endpoints") != list(endpoints)):
                    audit.append({"beat_index": beat.get("beat_index"), "sample_index": r,
                                  "field": name, "reason": "unavailable_metric_contains_value",
                                  "original": deepcopy(metric)})
                    metrics[name] = _metric_unavailable(metric, endpoints, "unavailable_metric_contains_value")
                continue
            points = [_sample(landmarks.get(key)) for key in endpoints]
            value = metric.get("value_ms")
            metric_reason = None
            if any(point is None for point in points):
                metric_reason = "guarded_endpoint_unavailable"
            elif metric.get("endpoints") != list(endpoints):
                metric_reason = "baseline_measurement_endpoint_identity_mismatch"
            elif span is None or not all(_in_span(point, span) for point in points):
                metric_reason = "interval_outside_qualified_span"
            elif not points[0] < points[1] or not _observed_interval(mask, *points):
                metric_reason = "invalid_or_excluded_interval_support"
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                metric_reason = "invalid_baseline_measurement"
            else:
                expected = (points[1] - points[0]) / fs * 1000
                if not math.isfinite(expected) or expected <= 0 or not math.isclose(
                    value, expected, rel_tol=1e-9, abs_tol=1e-6
                ):
                    metric_reason = "baseline_measurement_endpoint_mismatch"
            if metric_reason:
                audit.append({"beat_index": beat.get("beat_index"), "sample_index": r,
                              "field": name, "reason": metric_reason, "original": deepcopy(metric)})
                metrics[name] = _metric_unavailable(metric, endpoints, metric_reason)
        statuses = [point.get("status") for name, point in landmarks.items()
                    if name != "r_peak" and isinstance(point, dict)]
        complete = sum(status == "complete" for status in statuses)
        beat["status"] = "complete" if complete == len(statuses) and statuses else "partial" if complete else "unavailable"

    return {"candidate_id": CANDIDATE_ID, "experimental": True, "clinically_validated": False,
            "channel": channel, "sampling_rate": fs, "beats": beats, "audit": audit,
            "region_summary": None, "summary_reason": "research_guard_summary_not_computed"}
