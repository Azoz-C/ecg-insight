"""Validity-qualified measurements, retaining original sample coordinates."""

from itertools import pairwise

import numpy as np

from app.models import MeasurementStatus, QualifiedMeasurements
from app.processing.beats import segment_beats
from app.processing.features import rhythm_from_intervals, rhythm_metrics
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.rhythm import detect_events
from app.processing.validity import coverage, coverage_reasons, eligible_spans, unknown_validity

RHYTHM_VALUES = (
    "mean_hr",
    "median_hr",
    "min_hr",
    "max_hr",
    "mean_rr",
    "median_rr",
    "sdrr",
    "sdnn",
    "rmssd",
    "cv",
)
RHYTHM_COUNTS = ("valid_intervals", "excluded_intervals", "short_intervals", "long_intervals")


def qualified_rr(beats):
    """Only adjacent peaks in the SAME eligible span can form an RR interval."""
    rr, times, ids, excluded = [], [], [], 0
    for left, right in pairwise(beats):
        if left.span_id is None or left.span_id != right.span_id or left.channel != right.channel:
            excluded += 1
            continue
        rr.append(right.timestamp - left.timestamp)
        times.append(right.timestamp)
        ids.append(right.span_id)
    return rhythm_from_intervals(np.asarray(rr), np.asarray(times)), ids, excluded


def compose(summary, quality, beats, spans, cov, morphology, events=None):
    beats = [b.model_copy(deep=True) for b in beats]
    reasons = coverage_reasons(cov)
    if any(s.status == "unavailable" for s in spans):
        reasons.append("span_processing_unavailable")
    analyzed = any(s.status == "complete" for s in spans)
    if not analyzed:
        morphology = {**morphology, "complete_beats": None, "mean_similarity": None, "r_amplitude_sd": None}
    base_status = "partial" if reasons else "complete"
    status = {}

    def measured(key, value, unavailable="insufficient_qualified_rr"):
        status[key] = MeasurementStatus(
            status=base_status if value is not None else "unavailable",
            reasons=list(dict.fromkeys(reasons + ([unavailable] if value is None else []))),
        )

    rhythm, rr_ids, excluded = qualified_rr(beats)
    disjoint = len(spans) > 1
    if disjoint:
        # No existing scientifically specified disjoint-sequence aggregation.
        rhythm.sdrr = rhythm.rmssd = rhythm.cv = None
        morphology = {**morphology, "mean_similarity": None, "r_amplitude_sd": None}
    for key in RHYTHM_VALUES:
        reason = (
            "nn_labels_unavailable"
            if key == "sdnn"
            else "disjoint_segments_not_supported"
            if disjoint and key in ("sdrr", "rmssd", "cv")
            else "insufficient_qualified_peaks"
            if len(beats) < 2
            else "insufficient_qualified_rr"
        )
        measured(key, getattr(rhythm, key), reason)
    for key in RHYTHM_COUNTS:
        # Counts of actual observations can be zero. Median-relative short/long
        # counts are unavailable when their required median cannot be computed.
        available = analyzed and (
            key not in ("short_intervals", "long_intervals") or rhythm.median_rr is not None
        )
        measured(key, getattr(rhythm, key) if available else None)
        if not available:
            setattr(rhythm, key, None)
    measured("beats", len(beats) if analyzed else None, "no_analyzable_span")
    similarities = [b.morphology_similarity for b in beats if b.morphology_similarity is not None]
    similarity = float(np.mean(similarities)) if similarities and not disjoint else None
    amplitude = float(np.mean([b.r_amplitude for b in beats])) if beats else None
    measured("mean_r_amplitude", amplitude, "insufficient_qualified_peaks")
    measured(
        "morphology_similarity",
        similarity,
        "disjoint_segments_not_supported" if disjoint else "insufficient_complete_beat_windows",
    )
    for key in ("complete_beats", "mean_similarity", "r_amplitude_sd"):
        measured(
            key,
            morphology.get(key) if analyzed else None,
            "disjoint_segments_not_supported"
            if disjoint and key != "complete_beats"
            else "insufficient_complete_beat_windows",
        )

    # Neighbor RR is reconstructed within this request; selection boundaries do
    # not inherit neighboring beats from outside the requested region.
    for i, beat in enumerate(beats):
        previous = beats[i - 1] if i else None
        following = beats[i + 1] if i + 1 < len(beats) else None
        beat.previous_rr = (
            (beat.sample - previous.sample) / summary.sampling_rate * 1000
            if previous and previous.span_id == beat.span_id
            else None
        )
        beat.next_rr = (
            (following.sample - beat.sample) / summary.sampling_rate * 1000
            if following and following.span_id == beat.span_id
            else None
        )
        previous_seconds = (
            (beat.sample - previous.sample) / summary.sampling_rate
            if previous and previous.span_id == beat.span_id
            else None
        )
        beat.instantaneous_hr = (
            60 / previous_seconds
            if previous_seconds is not None and 0.25 <= previous_seconds <= 2.5
            else None
        )
        for key in ("previous_rr", "next_rr", "instantaneous_hr", "r_amplitude", "morphology_similarity"):
            value = getattr(beat, key)
            beat.measurement_status[key] = MeasurementStatus(
                status=base_status if value is not None else "unavailable",
                reasons=reasons
                if value is not None
                else [
                    *reasons,
                    "insufficient_qualified_neighbors"
                    if key != "morphology_similarity"
                    else "insufficient_complete_beat_windows",
                ],
            )
        beat.flags = []
    if events is None:
        events = []
        # Heuristic temporal events also retain continuity within a span.
        for span in spans:
            local = [b for b in beats if b.span_id == span.id]
            if local:
                events.extend(
                    detect_events(
                        local,
                        rhythm_metrics(np.asarray([b.timestamp for b in local])),
                        quality.model_copy(update={"windows": []}),
                    )
                )
        events.extend(e.model_copy(deep=True) for e in detect_events([], rhythm, quality))
    for event in events:
        event.measurement_status = MeasurementStatus(status=base_status, reasons=reasons)
    measured("flags", len(events) if analyzed else None, "no_analyzable_span")
    new_summary = summary.model_copy(
        update={
            "beats": len(beats) if analyzed else None,
            "flags": len(events) if analyzed else None,
            **{key: getattr(rhythm, key) for key in ("mean_hr", "min_hr", "max_hr", "mean_rr")},
        }
    )
    interpretation = (
        f"{len(beats)} qualified beats; mean instantaneous rate {rhythm.mean_hr:.1f} BPM and mean RR {rhythm.mean_rr:.0f} ms."
        if rhythm.mean_hr is not None
        else "Mean HR and mean RR unavailable: insufficient qualified RR within continuous observed data."
    )
    interpretation += " Data coverage describes availability, not ECG quality. Missing, interpolated, invalid and unknown data are excluded."
    if reasons:
        interpretation += " Exclusions/limitations: " + ", ".join(reasons) + "."
    return QualifiedMeasurements(
        coverage=cov,
        spans=spans,
        summary=new_summary,
        rhythm=rhythm,
        beats=beats,
        events=events,
        morphology=morphology,
        measurement_status=status,
        rr_span_ids=rr_ids,
        rr_exclusions={"crosses_excluded_gap": excluded},
        mean_r_amplitude=amplitude,
        morphology_similarity=similarity,
        interpretation=interpretation,
    )


def qualify_analysis(analysis, arrays):
    fs = analysis.summary.sampling_rate
    validity = analysis.data_validity
    spans = eligible_spans(validity, fs)
    cov = coverage(validity, fs, requested_duration=analysis.summary.duration)
    qualified_stages = {k: np.full(validity.samples, np.nan) for k in ("baseline", "bandpass", "filtered")}
    all_valid = cov.analysis_eligible_samples == validity.samples
    beats, morphologies = [], []
    for span in spans:
        try:
            if all_valid:
                stages = {k: arrays[k] for k in qualified_stages}
                local_beats = [b.model_copy(deep=True) for b in analysis.beats]
                morphology = analysis.morphology.copy()
                template, beat_time = arrays["template"], arrays["beat_time"]
            else:
                # Record-level import validation/interpolation already ran. The
                # finite observed slice needs no repair; use actual library
                # padding requirements, not the import's 3-second policy.
                stages, _ = filter_signal(
                    arrays["raw"][span.start : span.end], fs, analysis.processing_config
                )
                peaks, _ = detect_r_peaks(stages["filtered"], fs)
                local_beats, template, beat_time, morphology = segment_beats(stages["filtered"], peaks, fs)
        except ValueError as exc:
            if "padlen" not in str(exc):
                raise
            span.status = "unavailable"
            span.reasons = ["insufficient_filter_context"]
            span.detail = str(exc)
            continue
        for key, values in qualified_stages.items():
            values[span.start : span.end] = stages[key]
        arrays[f"qualified_template_{span.start}"] = template
        arrays["qualified_beat_time"] = beat_time
        for beat in local_beats:
            beat.index = len(beats) + 1
            beat.sample += span.start
            beat.timestamp = beat.sample / fs
            beat.channel, beat.span_id = validity.channel, span.id
            beats.append(beat)
        morphologies.append(morphology)
    morphology = (
        morphologies[0].copy()
        if len(morphologies) == 1
        else {
            "complete_beats": sum(m["complete_beats"] for m in morphologies),
            "mean_similarity": None,
            "r_amplitude_sd": None,
            "landmarks_status": "Not reliably detected",
            "method": "Independent complete R-aligned beat windows within each observed span; no combined template",
        }
    )
    if not spans:
        morphology["complete_beats"] = None
    arrays.update({"qualified_" + key: value for key, value in qualified_stages.items()})
    return compose(analysis.summary, analysis.quality, beats, spans, cov, morphology)


def legacy_qualified(analysis):
    validity = unknown_validity(
        analysis.summary.samples,
        analysis.import_configuration.selected_signal_column if analysis.import_configuration else "unknown",
    )
    return compose(
        analysis.summary,
        analysis.quality,
        [],
        [],
        coverage(validity, analysis.summary.sampling_rate, requested_duration=analysis.summary.duration),
        {
            "complete_beats": None,
            "mean_similarity": None,
            "r_amplitude_sd": None,
            "landmarks_status": "Not reliably detected",
            "method": "Historical provenance unavailable",
        },
        events=[],
    )


def qualify_segment(analysis, region):
    fs = analysis.summary.sampling_rate
    validity = analysis.data_validity or unknown_validity(analysis.summary.samples)
    lo, hi = int(np.ceil(region.start * fs)), min(validity.samples, int(np.floor(region.end * fs)) + 1)
    cov = coverage(validity, fs, lo, hi, region.end - region.start)
    parent = analysis.qualified or legacy_qualified(analysis)
    spans = [
        s.model_copy(
            update={
                "start": max(lo, s.start),
                "end": min(hi, s.end),
                "start_time": max(lo, s.start) / fs,
                "end_time": min(hi, s.end) / fs,
            }
        )
        for s in parent.spans
        if s.start < hi and s.end > lo
    ]
    beats = [b for b in parent.beats if lo <= b.sample < hi]
    similarities = [b.morphology_similarity for b in beats if b.morphology_similarity is not None]
    morphology = {
        **parent.morphology,
        "complete_beats": sum(
            any(
                s.id == b.span_id
                and b.sample - round(fs * 0.25) >= s.start
                and b.sample + round(fs * 0.45) < s.end
                for s in parent.spans
            )
            for b in beats
        ),
        "mean_similarity": float(np.mean(similarities)) if similarities else None,
        "r_amplitude_sd": float(np.std([b.r_amplitude for b in beats], ddof=1)) if len(beats) > 1 else None,
    }
    result = compose(
        analysis.summary.model_copy(update={"duration": region.end - region.start, "samples": hi - lo}),
        analysis.quality.model_copy(update={"windows": []}),
        beats,
        spans,
        cov,
        morphology,
        events=[
            e.model_copy(deep=True)
            for e in parent.events
            if e.start_time >= region.start and e.end_time <= region.end
        ],
    )
    return result
