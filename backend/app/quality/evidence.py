"""Localized descriptive quality evidence on the original, provenance-aware grid.

No learned classification, clean-signal label, or measurement eligibility decision
is made here. Windows are anchored at sample zero and never cross excluded data.
"""

from typing import Literal

import numpy as np
from pydantic import Field

from app.models import DataValidity, Model, QualityConfig, QualityFeature
from app.processing.validity import unknown_validity
from app.quality.clipping import clipping_features
from app.quality.common import feature as quality_feature
from app.quality.flatline import flatline_features
from app.quality.spectral import spectral_features
from app.quality.validity import signal_validity

METHOD_VERSION = "localized-input-evidence-v1.1"
WINDOW_SECONDS = 10
MAX_WINDOWS_PER_REQUEST = 1000
MAX_INTERVALS_PER_REQUEST = 10000


class EvidenceWindow(Model):
    start_sample: int
    end_sample: int
    analysis_start_sample: int
    analysis_end_sample: int
    status: Literal["assessed", "unassessed", "signal_invalid", "excluded"]
    stage0_status: Literal["available", "signal_invalid", "unsupported_input", "insufficient_evidence"]
    reasons: list[str] = Field(default_factory=list)
    sqis: dict[str, QualityFeature] = Field(default_factory=dict)


class ArtifactEvidence(Model):
    category: Literal["flatline", "clipping", "relative_variability"]
    start_sample: int
    end_sample: int
    status: Literal["candidate", "observed", "descriptive"]
    evidence: str
    method: str
    observed_value: float | None = None
    reason_code: str | None = None
    sampling_constraints: str | None = None
    limitations: list[str] = Field(default_factory=list)


class ExcludedRegion(Model):
    start_sample: int
    end_sample: int
    state: Literal["interpolated", "missing", "invalid", "unknown"]


class EvidenceCoverage(Model):
    requested_samples: int
    observed_samples: int
    excluded_samples: int
    assessed_samples: int


class QualityEvidence(Model):
    schema_version: int = 1
    recording_id: str
    revision: str
    channel: str
    sampling_rate: float
    sampling_rate_source: str | None = None
    input_signal: Literal["raw"] = "raw"
    config: QualityConfig
    start_sample: int
    end_sample: int
    method_version: str = METHOD_VERSION
    qualification: str = "descriptive_engineering_evidence_not_clinically_validated"
    assessment_status: Literal["available", "insufficient_evidence", "signal_invalid", "unsupported_input"]
    qrs_usability: Literal["unable_to_determine"] = "unable_to_determine"
    morphology_usability: Literal["unable_to_determine"] = "unable_to_determine"
    windows: list[EvidenceWindow]
    artifacts: list[ArtifactEvidence]
    excluded_regions: list[ExcludedRegion]
    coverage: EvidenceCoverage
    limitations: list[str]


def safe_numeric_vector(values):
    """Reject input that cannot be represented safely in floating calculations."""
    values = np.asarray(values)
    if values.dtype.kind in "iu" and (np.min(values) < -(2**53) or np.max(values) > 2**53):
        return None
    numeric = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(numeric)):
        return None
    if np.max(np.abs(numeric)) > np.sqrt(np.finfo(float).max) / 100:
        return None
    return numeric


def variability_evidence(raw, fs, base, left, right):
    """Localize the maximum relative variability without a quality threshold.

    This is descriptive evidence, not a calibrated artifact classifier.
    The comparison uses disjoint 2-second blocks and other blocks in this same
    observed/grid span; no reference is borrowed across a provenance gap.
    """
    step = round(2 * fs)
    blocks = [(i, i + step) for i in range(0, len(raw) - step + 1, step)]
    method = "Maximum raw-input two-second standard deviation / median of peer blocks; " + METHOD_VERSION
    notes = [
        "Dimensionless relative variability; beats, physiology, drift, electrode effects or noise can affect it.",
        "At least four disjoint two-second blocks are needed; no zero-reference ratio is manufactured.",
        "No artifact threshold is applied; this does not establish motion or artifact.",
    ]
    if len(blocks) < 4:
        return [], quality_feature(None, method, notes)
    scales = [float(np.std(raw[a:b], dtype=np.float64)) for a, b in blocks]
    maximum = None
    maximum_span = None
    for i, (a, b) in enumerate(blocks):
        reference = float(np.median(scales[:i] + scales[i + 1 :]))
        scale = scales[i]
        # A zero or underflowed reference cannot support a meaningful ratio.
        if reference <= 0 or not np.isfinite(reference) or not np.isfinite(scale):
            continue
        ratio = scale / reference
        if not np.isfinite(ratio):
            continue
        if maximum is None or ratio > maximum:
            maximum, maximum_span = float(ratio), [base + a, base + b]
    result = []
    if maximum_span:
        aa, bb = max(left, maximum_span[0]), min(right, maximum_span[1])
        if aa < bb:
            result.append(
                ArtifactEvidence(
                    category="relative_variability",
                    start_sample=aa,
                    end_sample=bb,
                    status="descriptive",
                    observed_value=maximum,
                    reason_code="maximum_relative_variability",
                    sampling_constraints="50–10000 Hz; at least four contiguous two-second blocks",
                    evidence=(
                        f"Maximum two-second standard deviation is {maximum:.2f} times the median of the "
                        "other two-second blocks in this analysis span. This is descriptive, not an artifact decision."
                    ),
                    method="Raw-input two-second standard deviation / median of peer blocks; "
                    + METHOD_VERSION,
                    limitations=[
                        "No threshold is used to identify interference or signal usability.",
                        "Normal waveform changes, beats, drift, electrode effects, or noise can change variability; no motion cause is established.",
                        "No result or low ratio does not establish absence of interference.",
                    ],
                )
            )
    return result, quality_feature(maximum, method, notes, {"max_span_samples": maximum_span})


def merge_plateau_fragments(items, fs):
    """Join touching same-method plateau fragments owned by adjacent grid spans."""
    merged = []
    last = {}
    for item in items:
        if item.category not in ("flatline", "clipping"):
            merged.append(item)
            continue
        key = (item.category, item.status, item.evidence, item.method, tuple(item.limitations))
        index = last.get(key)
        if index is not None and merged[index].end_sample == item.start_sample:
            prior = merged[index]
            merged[index] = prior.model_copy(
                update={
                    "end_sample": item.end_sample,
                    "observed_value": (item.end_sample - prior.start_sample) / fs,
                }
            )
        else:
            last[key] = len(merged)
            merged.append(item)
    return merged


def assess_evidence(
    raw,
    fs,
    validity: DataValidity | None,
    config: QualityConfig,
    recording_id: str,
    revision: str,
    start: int = 0,
    end: int | None = None,
    sampling_rate_source: str | None = None,
):
    """Assess observed spans only. End coordinates are exclusive, on the source grid.

    Region queries preserve the same fixed-grid analysis as full-recording queries:
    complete intersecting windows are assessed, then results are clipped to the
    requested bounds. No waveform samples are returned.
    """
    # Endpoint may provide an original-coordinate, bounded-memory sample view.
    x = raw if getattr(raw, "_quality_sample_view", False) else np.asarray(raw)
    if x.ndim != 1 or x.dtype.kind not in "iuf" or not np.isfinite(fs) or fs <= 0:
        raise ValueError("Expected a numeric signal vector and positive finite sampling rate.")
    n = len(x)
    end = n if end is None else end
    if not 0 <= start < end <= n:
        raise ValueError("Sample interval must be nonempty and lie within the recording.")
    validity = validity or unknown_validity(n)
    if validity.samples != n:
        raise ValueError("Validity sample count differs from the active channel.")
    width = max(1, round(WINDOW_SECONDS * fs))
    if (end - 1) // width - start // width + 1 > MAX_WINDOWS_PER_REQUEST:
        raise ValueError(
            "Requested interval is too large; request at most 1000 ten-second windows at a time."
        )
    windows, artifacts, excluded = [], [], []
    observed = assessed = 0
    supported_rate = 50 <= fs <= 10000
    for v in validity.intervals:
        if v.end <= start or v.start >= end:
            continue
        visible_a, visible_b = max(start, v.start), min(end, v.end)
        if v.state != "observed":
            excluded.append(ExcludedRegion(start_sample=visible_a, end_sample=visible_b, state=v.state))
            windows.append(
                EvidenceWindow(
                    start_sample=visible_a,
                    end_sample=visible_b,
                    analysis_start_sample=visible_a,
                    analysis_end_sample=visible_b,
                    status="excluded",
                    stage0_status="insufficient_evidence",
                    reasons=[f"{v.state}_data_excluded"],
                )
            )
            if len(windows) > MAX_INTERVALS_PER_REQUEST:
                raise ValueError("Too many provenance intervals; request a smaller sample interval.")
            continue
        observed += visible_b - visible_a
        # Intersect the observed span with fixed-grid windows, without joining gaps.
        cursor = max(v.start, (start // width) * width)
        while cursor < v.end and cursor < end:
            grid_end = min(n, (cursor // width + 1) * width)
            a, b = cursor, min(v.end, grid_end)
            left, right = max(a, start), min(b, end)
            if left >= right:
                cursor = b
                continue
            source = x[a:b]
            check = signal_validity(source, fs)
            reasons = []
            sqis = {}
            if not supported_rate:
                status, stage0, reasons = "unassessed", "unsupported_input", ["unsupported_sampling_rate"]
            elif check.status != "available":
                status, stage0, reasons = "signal_invalid", "signal_invalid", check.reasons
                if check.status == "no_signal_information" and b - a >= fs:
                    artifacts.append(
                        ArtifactEvidence(
                            category="flatline",
                            start_sample=left,
                            end_sample=right,
                            status="observed",
                            evidence="Constant observed samples contain no varying signal information.",
                            method="Exact constant samples; " + METHOD_VERSION,
                            limitations=["This does not determine the physiological or technical cause."],
                        )
                    )
            elif (y := safe_numeric_vector(source)) is None:
                status, stage0, reasons = "unassessed", "unsupported_input", ["numeric_range_unsupported"]
            else:
                stage0 = "available"
                spectral50 = spectral_features(y, fs, 50)
                spectral60 = spectral_features(y, fs, 60)
                sqis = dict(spectral50)
                sqis["powerline_50_ratio"] = spectral50["powerline_ratio"]
                sqis["powerline_60_ratio"] = spectral60["powerline_ratio"]
                if config.powerline_frequency == 60:
                    sqis["powerline_ratio"] = spectral60["powerline_ratio"]
                elif config.powerline_frequency is None:
                    sqis["powerline_ratio"] = quality_feature(
                        None,
                        "Selected mains Welch ratio",
                        ["Select 50 or 60 Hz; individual 50/60 Hz ratios are shown separately."],
                    )
                if b - a < 5 * fs:
                    status, reasons = "unassessed", ["observed_span_shorter_than_five_seconds"]
                else:
                    if any(
                        sqis[name].available
                        for name in (
                            "spectral_sqi",
                            "baseline_wander_ratio",
                            "powerline_50_ratio",
                            "powerline_60_ratio",
                        )
                    ):
                        status = "assessed"
                        if b - a < width:
                            reasons.append("partial_ten_second_window_descriptive_only")
                        assessed += right - left
                    else:
                        status, reasons = "unassessed", ["spectral_evidence_unavailable"]
                flat = flatline_features(y, fs, config.amplitude_resolution)
                clip = clipping_features(
                    y, fs, config.acquisition_min, config.acquisition_max, config.amplitude_resolution
                )
                sqis.update(
                    {"flat_fraction": flat["flat_fraction"], "clipping_fraction": clip["clipping_fraction"]}
                )
                variability, sqis["variability_peak_ratio"] = variability_evidence(y, fs, a, left, right)
                # One second of observed context allows >=1 s flat runs and
                # >=0.2 s clipping plateaus straddling grid boundaries to be
                # recognized. Ownership remains the current grid span.
                context_a = max(v.start, a - round(fs))
                context_b = min(v.end, b + round(fs))
                context = safe_numeric_vector(x[context_a:context_b])
                if context is None:
                    context_a, context = a, y
                flat_context = flatline_features(context, fs, config.amplitude_resolution)
                clip_context = clipping_features(
                    context, fs, config.acquisition_min, config.acquisition_max, config.amplitude_resolution
                )
                for category, feature in (
                    ("flatline", flat_context["flat_fraction"]),
                    ("clipping", clip_context["clipping_fraction"]),
                ):
                    for segment in feature.components.get("segments", []):
                        local_start = context_a + round(segment["start"] * fs)
                        local_end = context_a + round(segment["end"] * fs)
                        aa, bb = max(left, local_start), min(right, local_end)
                        if aa >= bb:
                            continue
                        known = category == "clipping" and feature.components.get("rails_known", False)
                        artifacts.append(
                            ArtifactEvidence(
                                category=category,
                                start_sample=aa,
                                end_sample=bb,
                                status="observed" if category == "flatline" else "candidate",
                                evidence=(
                                    "Sustained bounded-range plateau of at least one second."
                                    if category == "flatline"
                                    else "Sustained plateau at supplied acquisition rails."
                                    if known
                                    else "Sustained plateau at an observed signal extremum; acquisition rails are unknown."
                                ),
                                method=feature.method + "; " + METHOD_VERSION,
                                observed_value=(local_end - local_start) / fs,
                                reason_code="bounded_range_plateau"
                                if category == "flatline"
                                else "rail_plateau_candidate",
                                sampling_constraints="50–10000 Hz; sample-boundary coordinates",
                                limitations=feature.notes,
                            )
                        )
                        if len(artifacts) > MAX_INTERVALS_PER_REQUEST:
                            raise ValueError(
                                "Too many artifact intervals; request a smaller sample interval."
                            )
                artifacts.extend(variability)
                if len(artifacts) > MAX_INTERVALS_PER_REQUEST:
                    raise ValueError("Too many artifact intervals; request a smaller sample interval.")
            windows.append(
                EvidenceWindow(
                    start_sample=left,
                    end_sample=right,
                    status=status,
                    analysis_start_sample=a,
                    analysis_end_sample=b,
                    stage0_status=stage0,
                    reasons=reasons,
                    sqis=sqis,
                )
            )
            if len(windows) > MAX_INTERVALS_PER_REQUEST:
                raise ValueError("Too many provenance intervals; request a smaller sample interval.")
            cursor = b
    requested = end - start
    if not supported_rate:
        overall = "unsupported_input"
    elif assessed:
        overall = "available"
    elif windows and all(w.status == "signal_invalid" for w in windows):
        overall = "signal_invalid"
    else:
        overall = "insufficient_evidence"
    return QualityEvidence(
        recording_id=recording_id,
        revision=revision,
        channel=validity.channel,
        sampling_rate=fs,
        sampling_rate_source=sampling_rate_source,
        config=config,
        start_sample=start,
        end_sample=end,
        assessment_status=overall,
        windows=windows,
        artifacts=merge_plateau_fragments(artifacts, fs),
        excluded_regions=excluded,
        coverage=EvidenceCoverage(
            requested_samples=requested,
            observed_samples=observed,
            excluded_samples=requested - observed,
            assessed_samples=assessed,
        ),
        limitations=[
            "Descriptive SQIs do not establish QRS or morphology usability, or distinguish normal from abnormal ECG.",
            "Baseline and power-line ratios have no validated artifact threshold; motion cause cannot be established from this signal alone.",
            "Unassessed and excluded regions are not evidence of clean signal. Five-to-ten-second fragments are descriptive only.",
            "No machine-learning model is used, and these results do not change measurement eligibility.",
            "SQIs use each full indicated analysis span, which may extend beyond a requested region; artifact intervals are clipped to the request. One second of context supports plateaus across grid boundaries, but nonfinite data interrupt context and unknown rails remain heuristic.",
            "The localized maximum relative variability is descriptive, has no artifact cutoff, can reflect physiology and cannot identify motion.",
        ],
    )
