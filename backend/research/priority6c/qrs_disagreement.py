"""Research-only QRS onset agreement guard; never changes production detection.

This abstention experiment compares two existing production-library paths on
identical qualified R inputs. Agreement is not proof of physiological accuracy.
"""

from __future__ import annotations

import math
from copy import deepcopy
from itertools import pairwise

import numpy as np

from app.processing.delineation import CWT_ONSET_AGREEMENT_LIMIT_MS, HYBRID_METHOD, METHOD


def _sample(point):
    if not isinstance(point, dict) or point.get("status") != "complete":
        return None
    value = point.get("sample_index")
    return value if type(value) is int else None


def _point_time_valid(point, sample, fs):
    value = point.get("time_s")
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and math.isclose(value, sample / fs, rel_tol=1e-12, abs_tol=1e-12)
    )


def qrs_disagreement_guard(baseline, dwt, *, qualified_peaks, qualified_spans, observed):
    """Abstain when the hybrid and DWT onsets disagree beyond the existing 8-ms rule.

    All coordinates are source-grid samples. Callers must supply original-grid
    observation flags and the same qualified R peaks/spans used by both runs.
    This accepts no new onset and does not alter baseline or DWT inputs. It
    deliberately withholds region summaries because baseline summaries would
    be stale after an abstention. The audit contains per-beat source indices;
    persist only aggregate outputs unless separately authorized.
    """
    if baseline.get("method") != HYBRID_METHOD or dwt.get("method") != METHOD:
        raise ValueError("unexpected_comparison_methods")
    fs = baseline.get("sampling_rate")
    if isinstance(fs, bool) or not isinstance(fs, (int, float)) or not math.isfinite(fs) or fs <= 0:
        raise ValueError("invalid_sampling_rate")
    channel = baseline.get("channel")
    if not isinstance(channel, str) or not channel or dwt.get("channel") != channel:
        raise ValueError("mismatched_channel")
    if fs != dwt.get("sampling_rate") or baseline.get("region") != dwt.get("region"):
        raise ValueError("mismatched_grid_or_region")
    if baseline.get("method_version") != dwt.get("method_version"):
        raise ValueError("mismatched_method_versions")
    for result in (baseline, dwt):
        if result.get("coverage", {}).get("provenance") != "source":
            raise ValueError("source_validity_required")
        if result.get("coverage", {}).get("channel") != channel:
            raise ValueError("validity_channel_mismatch")
    mask = np.asarray(observed)
    if mask.ndim != 1 or mask.dtype != np.dtype(bool) or not len(mask):
        raise ValueError("explicit_boolean_observed_mask_required")
    region = baseline.get("region", {})
    lo, hi = region.get("start_sample"), region.get("end_sample")
    if type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi <= len(mask):
        raise ValueError("invalid_half_open_region")
    span_map = {}
    for span in qualified_spans:
        sid = span.get("id")
        start, end = span.get("start"), span.get("end")
        if (
            not isinstance(sid, str)
            or not sid
            or sid in span_map
            or type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(mask)
        ):
            raise ValueError("invalid_qualified_span")
        span_map[sid] = span
    by_start = sorted(span_map.values(), key=lambda span: span["start"])
    if any(a["end"] > b["start"] for a, b in pairwise(by_start)):
        raise ValueError("overlapping_qualified_spans")
    peak_map = {}
    for peak in qualified_peaks:
        value, sid = peak.get("sample_index"), peak.get("span_id")
        if (
            type(value) is not int
            or value in peak_map
            or sid not in span_map
            or peak.get("channel") != channel
        ):
            raise ValueError("invalid_qualified_peak")
        span = span_map[sid]
        if not span["start"] <= value < span["end"]:
            raise ValueError("qualified_peak_outside_span")
        peak_map[value] = sid
    base_beats, dwt_beats = baseline.get("beats"), dwt.get("beats")
    if (
        not isinstance(base_beats, list)
        or not isinstance(dwt_beats, list)
        or len(base_beats) != len(dwt_beats)
    ):
        raise ValueError("unaligned_beat_lists")
    keys = [(b.get("beat_index"), b.get("sample_index"), b.get("span_id")) for b in base_beats]
    if any(type(k[1]) is not int or not lo <= k[1] < hi for k in keys):
        raise ValueError("beat_outside_half_open_region")
    if len(set(keys)) != len(keys) or any(keys[i][1] >= keys[i + 1][1] for i in range(len(keys) - 1)):
        raise ValueError("duplicate_or_unsorted_beats")
    if keys != [(b.get("beat_index"), b.get("sample_index"), b.get("span_id")) for b in dwt_beats]:
        raise ValueError("unaligned_beats")
    out = deepcopy(baseline)
    out["method"] = "research_qrs_dwt_cwt_disagreement_abstention_v1"
    out["region_summary"] = None
    out["research_audit"] = []
    if out.get("status") == "complete":
        out["status"] = "partial"
    out["reasons"] = list(dict.fromkeys([*out.get("reasons", []), "research_qrs_only_unverified_pt"]))
    rejected = 0
    for b, d in zip(out["beats"], dwt_beats, strict=True):
        # Non-QRS waveforms are not qualified by this research candidate.
        suppressed = ("p_onset", "p_peak", "p_offset", "q_peak", "s_peak", "t_onset", "t_peak", "t_offset")
        out["research_audit"].append(
            {
                "beat_index": b["beat_index"],
                "reason": "research_qrs_only_unverified_pt",
                "raw_landmarks": {name: deepcopy(b["landmarks"][name]) for name in suppressed},
                "raw_measurements": {
                    name: deepcopy(b["measurements"][name]) for name in ("pr_ms", "qt_ms", "p_duration_ms")
                },
            }
        )
        for name in suppressed:
            b["landmarks"][name] = {
                "sample_index": None,
                "time_s": None,
                "amplitudes": {key: None for key in ("raw", "filtered", "baseline", "bandpass")},
                "status": "unavailable",
                "reason": "research_qrs_only_unverified_pt",
            }
        if b.get("status") == "complete":
            b["status"] = "partial"
        for name in ("pr_ms", "qt_ms", "p_duration_ms"):
            metric = b["measurements"][name]
            metric["value_ms"] = None
            metric["status"] = "unavailable"
            metric["reasons"] = list(
                dict.fromkeys([*metric.get("reasons", []), "research_qrs_only_unverified_pt"])
            )
        r, sid = b["sample_index"], b["span_id"]
        onset = _sample(b.get("landmarks", {}).get("qrs_onset"))
        other = _sample(d.get("landmarks", {}).get("qrs_onset"))
        reason = None
        invalidate_offset = False
        if type(r) is not int or peak_map.get(r) != sid or sid not in span_map:
            reason = "qualified_r_alignment_unavailable"
        else:
            span = span_map[sid]
            if span.get("channel") != channel or span.get("status") != "complete":
                reason = "qualified_span_unavailable"
            elif (
                _sample(b.get("landmarks", {}).get("r_peak")) != r
                or _sample(d.get("landmarks", {}).get("r_peak")) != r
            ):
                reason = "r_point_mismatch"
            elif onset is None or other is None:
                reason = "onset_candidate_unavailable"
            elif not all(
                _point_time_valid(point, value, fs)
                for point, value in (
                    (b["landmarks"]["qrs_onset"], onset),
                    (d["landmarks"]["qrs_onset"], other),
                    (b["landmarks"]["r_peak"], r),
                    (d["landmarks"]["r_peak"], r),
                )
            ):
                reason = "point_time_mapping_invalid"
            elif not (span["start"] <= onset < r < span["end"] and span["start"] <= other < r):
                reason = "onset_outside_qualified_context"
            elif not bool(mask[min(onset, other) : r + 1].all()):
                reason = "onset_context_not_observed"
            elif any(peak_map[p] == sid and min(onset, other) <= p < r for p in peak_map):
                reason = "intervening_qualified_r_peak"
            elif abs(onset - other) * 1000 > CWT_ONSET_AGREEMENT_LIMIT_MS * fs:
                reason = "dwt_hybrid_onset_disagreement"
            else:
                offset_point = b["landmarks"].get("qrs_offset")
                offset = _sample(offset_point)
                qrs_metric = b["measurements"]["qrs_duration_ms"]
                if qrs_metric.get("endpoints") != ["qrs_onset", "qrs_offset"]:
                    reason = "qrs_measurement_endpoint_mismatch"
                elif offset is not None and (
                    not _point_time_valid(offset_point, offset, fs)
                    or not r < offset < span["end"]
                    or not bool(mask[onset : offset + 1].all())
                    or any(peak_map[p] == sid and r < p <= offset for p in peak_map)
                ):
                    reason = "qrs_offset_or_support_invalid"
                    invalidate_offset = True
                elif (qrs_metric.get("status") == "complete") != (qrs_metric.get("value_ms") is not None):
                    reason = "qrs_duration_inconsistent"
                elif qrs_metric.get("value_ms") is not None:
                    value = qrs_metric["value_ms"]
                    if (
                        offset is None
                        or isinstance(value, bool)
                        or not isinstance(value, (int, float))
                        or not math.isfinite(value)
                        or value <= 0
                        or qrs_metric.get("status") != "complete"
                        or not math.isclose(value, (offset - onset) / fs * 1000, rel_tol=1e-12, abs_tol=1e-9)
                    ):
                        reason = "qrs_duration_inconsistent"
        # Validate the independent offset even if the onset comparison already failed.
        # This prevents an invalid retained offset from appearing complete.
        offset_point = b.get("landmarks", {}).get("qrs_offset")
        offset = _sample(offset_point)
        span = span_map.get(sid)
        bad_offset = False
        if offset is None:
            bad_offset = bool(
                isinstance(offset_point, dict)
                and (offset_point.get("status") == "complete" or offset_point.get("sample_index") is not None)
            )
        elif (
            (
                type(r) is not int
                or peak_map.get(r) != sid
                or span is None
                or span.get("channel") != channel
                or span.get("status") != "complete"
                or not span["start"] <= r < offset < span["end"]
                or not _point_time_valid(offset_point, offset, fs)
            )
            or not bool(mask[r : offset + 1].all())
            or any(peak_map[p] == sid and r < p <= offset for p in peak_map)
        ):
            bad_offset = True
        if bad_offset:
            invalidate_offset = True
            reason = reason or "qrs_offset_or_support_invalid"
        r_point = b.get("landmarks", {}).get("r_peak")
        bad_r = (
            type(r) is not int
            or peak_map.get(r) != sid
            or span is None
            or span.get("channel") != channel
            or span.get("status") != "complete"
            or not span["start"] <= r < span["end"]
            or not bool(mask[r])
            or _sample(r_point) != r
            or not _point_time_valid(r_point, r, fs)
        )
        raw_r = deepcopy(r_point)
        if bad_r:
            reason = reason or "qualified_r_alignment_unavailable"
            invalidate_offset = True
            b["landmarks"]["r_peak"] = {
                "sample_index": None,
                "time_s": None,
                "amplitudes": {key: None for key in ("raw", "filtered", "baseline", "bandpass")},
                "status": "unavailable",
                "reason": "qualified_r_alignment_unavailable",
            }
        if reason is None:
            continue
        rejected += 1
        raw = deepcopy(b.get("landmarks", {}).get("qrs_onset"))
        raw_offset = deepcopy(b.get("landmarks", {}).get("qrs_offset"))
        raw_qrs_duration = deepcopy(b.get("measurements", {}).get("qrs_duration_ms"))
        offset_reason = (
            "qrs_offset_or_support_invalid"
            if bad_offset
            else ("qualified_r_alignment_unavailable" if bad_r else None)
        )
        b["landmarks"]["qrs_onset"] = {
            "sample_index": None,
            "time_s": None,
            "amplitudes": {key: None for key in ("raw", "filtered", "baseline", "bandpass")},
            "status": "unavailable",
            "reason": reason,
        }
        if invalidate_offset:
            b["landmarks"]["qrs_offset"] = {
                "sample_index": None,
                "time_s": None,
                "amplitudes": {key: None for key in ("raw", "filtered", "baseline", "bandpass")},
                "status": "unavailable",
                "reason": offset_reason or reason,
            }
        for name in ("pr_ms", "qrs_duration_ms", "qt_ms"):
            metric = b["measurements"][name]
            metric["value_ms"] = None
            metric["status"] = "unavailable"
            metric["reasons"] = list(
                dict.fromkeys(
                    [*metric.get("reasons", []), reason, *([offset_reason] if offset_reason else [])]
                )
            )
        if b.get("status") == "complete":
            b["status"] = "partial"
        out["research_audit"].append(
            {
                "beat_index": b["beat_index"],
                "raw_onset": raw,
                "raw_offset": raw_offset,
                "raw_qrs_duration": raw_qrs_duration,
                "offset_reason": offset_reason,
                "raw_r": raw_r,
                "dwt_onset_sample": other,
                "reason": reason,
            }
        )
    if rejected:
        if out.get("status") == "complete":
            out["status"] = "partial"
        out["reasons"] = list(dict.fromkeys([*out.get("reasons", []), "research_qrs_abstentions"]))
    return out
