"""Experimental, validity-qualified waveform delineation.

This layer consumes the existing qualified filtered signal and qualified R peaks.
It never fills, concatenates, filters, or detects peaks in a second signal path.
"""

from collections import OrderedDict
from importlib.metadata import PackageNotFoundError, version
from threading import RLock

import numpy as np

from app.processing.validity import coverage, coverage_reasons, unknown_validity

METHOD = "NeuroKit2 ecg_delineate(method='dwt')"
HYBRID_METHOD = "NeuroKit2 DWT landmarks with CWT QRS-onset refinement and DWT fallback"
AGREEMENT_METHOD = (
    "NeuroKit2 DWT landmarks with CWT QRS-onset refinement when candidates differ by more than 8 ms"
)
PROMINENCE_METHOD = "NeuroKit2 ecg_delineate(method='prominence'; Emrich et al. 2024 defaults)"
CWT_ONSET_AGREEMENT_LIMIT_MS = 8.0
PROMINENCE_REPLACEMENT_LIMITS_MS = {
    # These candidate-agreement limits were selected by leave-one-record-out
    # development comparisons. None means fallback only when DWT is absent.
    "p_onset": None,
    "p_peak": None,
    "p_offset": 0.0,
    "qrs_onset": 20.0,
    "qrs_offset": 80.0,
    "t_onset": 40.0,
    "t_peak": 80.0,
    "t_offset": 64.0,
}
_PROMINENCE_REPLACEMENT_ORDER = (
    "p_onset",
    "p_peak",
    "p_offset",
    "qrs_onset",
    "t_onset",
    "t_peak",
    "t_offset",
    "qrs_offset",
)
_HYBRID_METHODS = {"dwt_cwt_onset", "dwt_cwt_agreement", "dwt_prominence_guarded"}
_DELINEATION_METHODS = {"dwt", "cwt", "prominence", *_HYBRID_METHODS}
LANDMARK_KEYS = {
    "p_onset": "ECG_P_Onsets",
    "p_peak": "ECG_P_Peaks",
    "p_offset": "ECG_P_Offsets",
    "qrs_onset": "ECG_R_Onsets",
    "q_peak": "ECG_Q_Peaks",
    "r_peak": None,
    "s_peak": "ECG_S_Peaks",
    "qrs_offset": "ECG_R_Offsets",
    "t_onset": "ECG_T_Onsets",
    "t_peak": "ECG_T_Peaks",
    "t_offset": "ECG_T_Offsets",
}
MEASUREMENTS = {
    "pr_ms": ("p_onset", "qrs_onset"),
    "qrs_duration_ms": ("qrs_onset", "qrs_offset"),
    "qt_ms": ("qrs_onset", "t_offset"),
    "p_duration_ms": ("p_onset", "p_offset"),
}

_CACHE_LIMIT = 3
_CACHE: OrderedDict[tuple[str, str, int, int, str], dict] = OrderedDict()
_CACHE_LOCK = RLock()


def _version() -> str:
    try:
        return version("neurokit2")
    except PackageNotFoundError:
        return "unavailable"


def _status(status: str, reasons=()) -> dict:
    return {"status": status, "reasons": list(dict.fromkeys(reasons))}


def _point_unavailable(reason: str) -> dict:
    return {
        "sample_index": None,
        "time_s": None,
        "amplitudes": {"raw": None, "filtered": None, "baseline": None, "bandpass": None},
        "status": "unavailable",
        "reason": reason,
    }


def _empty_beat(beat, reason: str) -> dict:
    landmarks = {key: _point_unavailable(reason) for key in LANDMARK_KEYS}
    landmarks["r_peak"] = {
        "sample_index": int(beat.sample),
        "time_s": float(beat.timestamp),
        "amplitudes": {"raw": None, "filtered": None, "baseline": None, "bandpass": None},
        "status": "complete",
        "reason": None,
    }
    return {
        "beat_index": int(beat.index),
        "sample_index": int(beat.sample),
        "time_s": float(beat.timestamp),
        "span_id": beat.span_id,
        "status": "unavailable",
        "landmarks": landmarks,
        "measurements": {
            key: {
                "value_ms": None,
                "status": "unavailable",
                "reasons": [reason],
                "endpoints": list(endpoints),
            }
            for key, endpoints in MEASUREMENTS.items()
        },
    }


def _amplitudes(arrays: dict, sample: int) -> dict:
    result = {}
    for key, array_name in (
        ("raw", "raw"),
        ("filtered", "qualified_filtered"),
        ("baseline", "qualified_baseline"),
        ("bandpass", "qualified_bandpass"),
    ):
        values = arrays.get(array_name)
        value = None if values is None or sample >= len(values) else float(values[sample])
        result[key] = value if value is not None and np.isfinite(value) else None
    return result


def _landmark(sample: int, fs: float, arrays: dict) -> dict:
    return {
        "sample_index": sample,
        "time_s": float(sample / fs),
        "amplitudes": _amplitudes(arrays, sample),
        "status": "complete",
        "reason": None,
    }


def _invalidate(landmarks: dict, names: tuple[str, ...], reason: str) -> None:
    for name in names:
        point = landmarks[name]
        if point["status"] == "complete":
            landmarks[name] = _point_unavailable(reason)


def _check_landmark_order(landmarks: dict) -> None:
    """Fail closed on impossible local order without shifting another beat's output."""
    checks = (
        (("p_onset", "p_peak"), ("p_onset", "p_peak", "p_offset"), "p_onset_after_p_peak"),
        (("p_peak", "p_offset"), ("p_onset", "p_peak", "p_offset"), "p_peak_after_p_offset"),
        (("p_offset", "qrs_onset"), ("p_onset", "p_peak", "p_offset"), "p_offset_after_qrs_onset"),
        (("qrs_onset", "r_peak"), ("qrs_onset", "qrs_offset"), "qrs_onset_after_r_peak"),
        (("r_peak", "qrs_offset"), ("qrs_onset", "qrs_offset"), "qrs_offset_before_r_peak"),
        (("qrs_onset", "q_peak"), ("q_peak",), "q_peak_before_qrs_onset"),
        (("q_peak", "r_peak"), ("q_peak",), "q_peak_after_r_peak"),
        (("r_peak", "s_peak"), ("s_peak",), "s_peak_before_r_peak"),
        (("s_peak", "qrs_offset"), ("s_peak",), "s_peak_after_qrs_offset"),
        (("qrs_offset", "t_onset"), ("t_onset", "t_peak", "t_offset"), "t_onset_before_qrs_offset"),
        (("t_onset", "t_peak"), ("t_onset", "t_peak", "t_offset"), "t_onset_after_t_peak"),
        (("t_peak", "t_offset"), ("t_onset", "t_peak", "t_offset"), "t_peak_after_t_offset"),
    )
    for (left, right), invalidate, reason in checks:
        a, b = landmarks[left], landmarks[right]
        if a["status"] == "complete" and b["status"] == "complete" and a["sample_index"] > b["sample_index"]:
            _invalidate(landmarks, invalidate, reason)


def _measure(landmarks: dict, endpoints: tuple[str, str], fs: float) -> dict:
    start, end = endpoints
    a, b = landmarks[start], landmarks[end]
    missing = [
        point.get("reason") or f"{name}_unavailable"
        for name, point in ((start, a), (end, b))
        if point["status"] != "complete"
    ]
    if missing:
        return {
            "value_ms": None,
            "status": "unavailable",
            "reasons": list(dict.fromkeys(missing)),
            "endpoints": list(endpoints),
        }
    samples = b["sample_index"] - a["sample_index"]
    if samples <= 0:
        return {
            "value_ms": None,
            "status": "unavailable",
            "reasons": ["nonpositive_interval_from_landmarks"],
            "endpoints": list(endpoints),
        }
    return {
        "value_ms": float(samples / fs * 1000),
        "status": "complete",
        "reasons": [],
        "endpoints": list(endpoints),
    }


def _empty_result(beat, reason: str, fs: float) -> dict:
    result = _empty_beat(beat, reason)
    result["landmarks"]["r_peak"]["time_s"] = float(beat.sample / fs)
    return result


def _cwt_r_onsets(signal: np.ndarray, rpeaks: np.ndarray, fs: float) -> list:
    """Run only NeuroKit2's CWT QRS-boundary stage.

    NeuroKit2 0.3.0's public CWT method also calculates P/T peaks and their
    boundaries, even though the hybrid consumes only CWT QRS onsets. Calling
    its pinned boundary helper computes one CWT matrix instead of repeating
    the transform for those unused landmarks.
    """
    from neurokit2.ecg.ecg_delineate import _onset_offset_delineator

    onsets, _ = _onset_offset_delineator(
        signal, rpeaks, peak_type="rpeaks", sampling_rate=fs
    )
    return list(onsets)


def _align_library_landmarks(waves, beat_count: int) -> dict:
    aligned = {}
    for name, library_key in LANDMARK_KEYS.items():
        if library_key is None:
            continue
        values = waves.get(library_key) if isinstance(waves, dict) else None
        if values is None:
            aligned[name] = None
        else:
            try:
                aligned[name] = list(values) if len(values) == beat_count else False
            except TypeError:
                aligned[name] = False
    return aligned


def _delineate_span(
    span, signal: np.ndarray, beats: list, fs: float, arrays: dict, nk, method: str = "dwt"
) -> list[dict]:
    local_rpeaks = np.asarray([beat.sample - span.start for beat in beats], dtype=int)
    base_method = "dwt" if method in _HYBRID_METHODS else method
    if len(local_rpeaks) < 2:
        return [
            _empty_result(beat, f"insufficient_r_peaks_for_{base_method}_rate", fs) for beat in beats
        ]

    if not np.isfinite(signal).all():
        return [_empty_result(beat, "qualified_signal_contains_nonfinite_samples", fs) for beat in beats]

    rr_samples = float(np.median(np.diff(local_rpeaks)))
    # NeuroKit2's published DWT defaults search the P/T peaks and their
    # boundaries over a maximum span of 0.8 median RR after the R peak. Beats
    # whose required context reaches an observed-span edge are unavailable.
    context = int(np.ceil(0.8 * rr_samples))
    try:
        _, waves = nk.ecg_delineate(
            signal,
            rpeaks=local_rpeaks,
            sampling_rate=fs,
            method=base_method,
            show=False,
            check=False,
        )
    except Exception as exc:  # Surface failure for each affected beat in the API.  # noqa: BLE001
        reason = f"{base_method}_processing_failed:{type(exc).__name__}"
        return [_empty_result(beat, reason, fs) for beat in beats]

    cwt_onsets = None
    if method in {"dwt_cwt_onset", "dwt_cwt_agreement"}:
        try:
            proposed = _cwt_r_onsets(signal, local_rpeaks, fs)
            if len(proposed) == len(beats):
                cwt_onsets = proposed
        except Exception:  # A failed optional refinement falls back to the qualified DWT landmark.  # noqa: BLE001
            cwt_onsets = None
    prominence_aligned = None
    if method == "dwt_prominence_guarded":
        try:
            _, prominence_waves = nk.ecg_delineate(
                signal,
                rpeaks=local_rpeaks,
                sampling_rate=fs,
                method="prominence",
                show=False,
                check=False,
            )
            prominence_aligned = _align_library_landmarks(prominence_waves, len(beats))
        except Exception:  # Preserve DWT results if the optional method fails.  # noqa: BLE001
            prominence_aligned = None

    aligned = _align_library_landmarks(waves, len(beats))

    output = []
    for i, beat in enumerate(beats):
        local_r = int(local_rpeaks[i])
        result = _empty_result(beat, "delineator_missing_landmark", fs)
        landmarks = result["landmarks"]
        landmarks["r_peak"] = _landmark(int(beat.sample), fs, arrays)
        context_missing = local_r < context or len(signal) - 1 - local_r < context
        if context_missing:
            reason = "insufficient_observed_context_at_span_boundary"
            for name in LANDMARK_KEYS:
                if name != "r_peak":
                    landmarks[name] = _point_unavailable(reason)
        else:
            for name in LANDMARK_KEYS:
                if name == "r_peak":
                    continue
                values = aligned.get(name)
                value = values[i] if isinstance(values, list) else None
                try:
                    finite = value is not None and bool(np.isfinite(value))
                except (TypeError, ValueError):
                    finite = False
                if not finite:
                    reason = (
                        "delineator_landmark_not_returned"
                        if values is None
                        else "delineator_output_not_aligned_to_r_peaks"
                        if values is False
                        else "delineator_missing_landmark"
                    )
                    landmarks[name] = _point_unavailable(reason)
                    continue
                local_sample = int(value)
                if not 0 <= local_sample < len(signal):
                    landmarks[name] = _point_unavailable("landmark_outside_observed_span")
                    continue
                landmarks[name] = _landmark(span.start + local_sample, fs, arrays)
            if cwt_onsets is not None:
                candidate = cwt_onsets[i]
                try:
                    candidate_valid = candidate is not None and bool(np.isfinite(candidate))
                except (TypeError, ValueError):
                    candidate_valid = False
                if candidate_valid:
                    candidate_sample = int(candidate)
                    # NeuroKit2 CWT first searches 0.1 s before R, then searches
                    # another 100 samples before its selected wavelet peak.
                    # Require that complete implementation-defined support and
                    # retain DWT whenever the returned point falls outside it.
                    cwt_window = int(0.1 * fs) + 100
                    if (
                        local_r >= cwt_window
                        and 0 <= candidate_sample < local_r
                        and local_r - candidate_sample <= cwt_window
                    ):
                        dwt_onset = landmarks["qrs_onset"]
                        retain_dwt = (
                            method == "dwt_cwt_agreement"
                            and dwt_onset["status"] == "complete"
                            and abs(span.start + candidate_sample - dwt_onset["sample_index"])
                            * 1000
                            / fs
                            <= CWT_ONSET_AGREEMENT_LIMIT_MS
                        )
                        if not retain_dwt:
                            landmarks["qrs_onset"] = _landmark(
                                span.start + candidate_sample, fs, arrays
                            )
            if prominence_aligned is not None:
                for name in _PROMINENCE_REPLACEMENT_ORDER:
                    limit_ms = PROMINENCE_REPLACEMENT_LIMITS_MS[name]
                    values = prominence_aligned.get(name)
                    candidate = values[i] if isinstance(values, list) else None
                    try:
                        candidate_valid = candidate is not None and bool(np.isfinite(candidate))
                    except (TypeError, ValueError):
                        candidate_valid = False
                    if not candidate_valid:
                        continue
                    candidate_sample = int(candidate)
                    if not 0 <= candidate_sample < len(signal):
                        continue
                    current = landmarks[name]
                    if current["status"] != "complete":
                        use_candidate = True
                    elif limit_ms is None:
                        use_candidate = False
                    else:
                        use_candidate = (
                            abs(span.start + candidate_sample - current["sample_index"]) * 1000 / fs
                            > limit_ms
                        )
                    if name == "qrs_offset" and use_candidate:
                        t_onset = landmarks["t_onset"]
                        candidate_global = span.start + candidate_sample
                        if (
                            t_onset["status"] == "complete"
                            and candidate_global > t_onset["sample_index"]
                        ):
                            use_candidate = False
                    if use_candidate:
                        landmarks[name] = _landmark(span.start + candidate_sample, fs, arrays)
            _check_landmark_order(landmarks)
            if prominence_aligned is not None:
                # If ordering or DWT omissions leave P/T landmarks unavailable,
                # try the corresponding prominence points as a guarded fallback.
                recovered = False
                for name in (
                    "p_onset",
                    "p_peak",
                    "p_offset",
                    "t_onset",
                    "t_peak",
                    "t_offset",
                ):
                    if landmarks[name]["status"] == "complete":
                        continue
                    values = prominence_aligned.get(name)
                    candidate = values[i] if isinstance(values, list) else None
                    try:
                        candidate_valid = candidate is not None and bool(np.isfinite(candidate))
                    except (TypeError, ValueError):
                        candidate_valid = False
                    if not candidate_valid:
                        continue
                    candidate_sample = int(candidate)
                    if 0 <= candidate_sample < len(signal):
                        landmarks[name] = _landmark(span.start + candidate_sample, fs, arrays)
                        recovered = True
                if recovered:
                    _check_landmark_order(landmarks)

        result["measurements"] = {
            name: _measure(landmarks, endpoints, fs) for name, endpoints in MEASUREMENTS.items()
        }
        statuses = [landmarks[name]["status"] for name in LANDMARK_KEYS if name != "r_peak"]
        available = sum(value == "complete" for value in statuses)
        result["status"] = (
            "complete" if available == len(statuses) else "partial" if available else "unavailable"
        )
        output.append(result)
    return output


def _compute_region(analysis, arrays: dict, lo: int, hi: int, method: str = "dwt") -> dict:
    fs = float(analysis.summary.sampling_rate)
    qualified = analysis.qualified
    if analysis.data_validity is None or analysis.data_validity.provenance != "source":
        return {"version": _version(), "beats": [], "reasons": ["validity_provenance_unavailable"]}
    if qualified is None:
        return {"version": _version(), "beats": [], "reasons": ["qualified_r_peaks_unavailable"]}
    signal = arrays.get("qualified_filtered")
    if signal is None or len(signal) != analysis.data_validity.samples:
        return {"version": _version(), "beats": [], "reasons": ["qualified_filtered_signal_unavailable"]}

    beats_by_span = {}
    for beat in qualified.beats:
        if beat.span_id is not None and beat.channel == analysis.data_validity.channel:
            beats_by_span.setdefault(beat.span_id, []).append(beat)

    try:
        import neurokit2 as nk
    except ImportError:
        rows = [
            _empty_result(beat, "delineation_dependency_unavailable", fs)
            for beat in qualified.beats
            if lo <= beat.sample < hi
        ]
        return {"version": "unavailable", "beats": rows, "reasons": ["delineation_dependency_unavailable"]}

    results = []
    reasons = []
    for span in qualified.spans:
        span_beats = beats_by_span.get(span.id, [])
        target_beats = [beat for beat in span_beats if lo <= beat.sample < hi]
        if not target_beats:
            continue
        if span.status != "complete":
            results.extend(
                _empty_result(beat, "qualified_span_processing_unavailable", fs) for beat in target_beats
            )
            reasons.append("qualified_span_processing_unavailable")
            continue
        span_beats.sort(key=lambda beat: beat.sample)
        target_samples = {beat.sample for beat in target_beats}
        target_positions = [index for index, beat in enumerate(span_beats) if beat.sample in target_samples]
        first = max(0, min(target_positions) - 1)
        last = min(len(span_beats) - 1, max(target_positions) + 1)
        context_beats = span_beats[first : last + 1]
        context_rpeaks = np.asarray([beat.sample for beat in context_beats], dtype=int)
        rr_samples = float(np.median(np.diff(context_rpeaks))) if len(context_rpeaks) >= 2 else 0
        context = int(np.ceil(0.8 * rr_samples))
        crop_start = max(int(span.start), int(context_rpeaks[0]) - context)
        crop_end = min(int(span.end), int(context_rpeaks[-1]) + context + 1)
        local_span = span.model_copy(
            update={
                "start": crop_start,
                "end": crop_end,
                "start_time": crop_start / fs,
                "end_time": crop_end / fs,
            }
        )
        local_signal = np.asarray(signal[crop_start:crop_end], dtype=float)
        delineated = _delineate_span(local_span, local_signal, context_beats, fs, arrays, nk, method)
        results.extend(beat for beat in delineated if lo <= beat["sample_index"] < hi)

    results.sort(key=lambda beat: (beat["sample_index"], beat["beat_index"]))
    return {"version": _version(), "beats": results, "reasons": reasons}


def _cached_region(
    record_id: str, revision: str, analysis, arrays: dict, lo: int, hi: int, method: str = "dwt"
) -> dict:
    key = (record_id, revision, lo, hi, method)
    with _CACHE_LOCK:
        result = _CACHE.get(key)
        if result is not None:
            _CACHE.move_to_end(key)
            return result
    result = _compute_region(analysis, arrays, lo, hi, method)
    with _CACHE_LOCK:
        _CACHE[key] = result
        _CACHE.move_to_end(key)
        while len(_CACHE) > _CACHE_LIMIT:
            _CACHE.popitem(last=False)
    return result


def _region_summary(beats: list[dict], coverage_value, reason_codes: list[str], span_ids: set[str]) -> dict:
    output = {}
    for name in MEASUREMENTS:
        values = [
            beat["measurements"][name]["value_ms"]
            for beat in beats
            if beat["measurements"][name]["value_ms"] is not None
        ]
        unavailable = len(beats) - len(values)
        reasons = list(reason_codes)
        if not beats:
            reasons.append("no_qualified_beats_in_region")
        if len(span_ids) > 1:
            reasons.append("disjoint_segments_not_aggregated")
        if len(span_ids) > 1 or not values:
            median = None
            status = "unavailable"
        else:
            median = float(np.median(values))
            partial = bool(unavailable or reason_codes or coverage_value.analysis_eligible_fraction != 1)
            status = "partial" if partial else "complete"
        if unavailable and values:
            reasons.append("some_beat_measurements_unavailable")
        if status == "unavailable" and not reasons:
            reasons.append("no_qualified_measurements")
        output[name] = {
            "median_ms": median,
            "qualified_beats": len(values) if len(span_ids) <= 1 else 0,
            "unavailable_beats": unavailable,
            "status": _status(status, reasons),
        }
    return output


def delineate_region(
    record_id: str, analysis, arrays: dict, start: float, end: float, method: str = "dwt"
) -> dict:
    """Return cached experimental delineation for one source-time region.

    The HTTP endpoint selects the guarded DWT/CWT QRS-onset hybrid. DWT,
    NeuroKit2 prominence, and the other experimental variants remain available
    for reproducible offline comparisons; none changes the production R-peak
    path.
    """
    method = method.lower()
    if method not in _DELINEATION_METHODS:
        raise ValueError(
            "Delineation method must be 'dwt', 'cwt', 'prominence', "
            "'dwt_cwt_onset', or 'dwt_cwt_agreement'."
        )
    fs = float(analysis.summary.sampling_rate)
    duration = float(analysis.summary.duration)
    if (
        not np.isfinite(start)
        or not np.isfinite(end)
        or end <= start
        or start > duration
        or end > duration + 1e-6
    ):
        raise ValueError("Delineation region must lie within this recording.")

    sample_count = int(analysis.summary.samples)
    validity = analysis.data_validity or unknown_validity(sample_count)
    lo = min(sample_count, max(0, int(np.ceil(start * fs))))
    hi = min(sample_count, max(lo, int(np.floor(end * fs)) + 1))
    region_coverage = coverage(validity, fs, lo, hi, end - start)
    reasons = coverage_reasons(region_coverage)
    if validity.provenance != "source":
        reasons.append("validity_provenance_unavailable")

    cached = _cached_region(record_id, analysis.revision, analysis, arrays, lo, hi, method)
    reasons.extend(cached["reasons"])
    beats = cached["beats"]
    region_span_ids = {
        span.id
        for span in (analysis.qualified.spans if analysis.qualified else [])
        if span.start < hi and span.end > lo
    }
    summary = _region_summary(beats, region_coverage, list(dict.fromkeys(reasons)), region_span_ids)

    unavailable_landmarks = sum(
        point["status"] != "complete"
        for beat in beats
        for name, point in beat["landmarks"].items()
        if name != "r_peak"
    )
    if unavailable_landmarks:
        reasons.append("some_waveform_landmarks_unavailable")
    if len(region_span_ids) > 1:
        reasons.append("region_contains_disjoint_observed_spans")
    reasons = list(dict.fromkeys(reasons))
    if not beats:
        status = "unavailable"
        reasons.append("no_qualified_beats_in_region")
    elif reasons or any(value["status"]["status"] != "complete" for value in summary.values()):
        status = "partial"
    else:
        status = "complete"

    import_configuration = analysis.import_configuration
    rate_source = getattr(import_configuration, "sampling_rate_source", None) or "unknown"
    return {
        "schema_version": 1,
        "experimental": True,
        "clinically_validated": False,
        "method": {
            "dwt": METHOD,
            "cwt": "NeuroKit2 ecg_delineate(method='cwt')",
            "prominence": PROMINENCE_METHOD,
            "dwt_cwt_onset": HYBRID_METHOD,
            "dwt_cwt_agreement": AGREEMENT_METHOD,
            "dwt_prominence_guarded": (
                "NeuroKit2 DWT plus Emrich prominence candidates with development-frozen "
                "candidate-agreement limits and order safeguards"
            ),
        }[method],
        "method_version": cached["version"],
        "channel": validity.channel,
        "sampling_rate": fs,
        "sampling_rate_source": rate_source,
        "time_mapping": "time_s = original_sample_index / sampling_rate (zero-origin viewer grid)",
        "region": {"start": float(start), "end": float(end), "start_sample": lo, "end_sample": hi},
        "coverage": region_coverage.model_dump(mode="json"),
        "status": status,
        "reasons": reasons,
        "beat_count": len(beats),
        "beats": beats,
        "region_summary": summary,
    }
