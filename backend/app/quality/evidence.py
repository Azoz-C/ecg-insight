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
from app.quality.flatline import flatline_features
from app.quality.spectral import spectral_features
from app.quality.validity import signal_validity

METHOD_VERSION = "localized-input-evidence-v1.0"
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
    category: Literal["flatline", "clipping"]
    start_sample: int
    end_sample: int
    status: Literal["candidate", "observed"]
    evidence: str
    method: str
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
    x = np.asarray(raw)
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
            y = x[a:b]
            check = signal_validity(y, fs)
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
                            method="Exact constant samples; localized-input-evidence-v1.0",
                            limitations=["This does not determine the physiological or technical cause."],
                        )
                    )
            elif np.max(np.abs(y)) > np.sqrt(np.finfo(float).max) / 100:
                status, stage0, reasons = "unassessed", "unsupported_input", ["numeric_range_unsupported"]
            else:
                stage0 = "available"
                if b - a < 5 * fs:
                    status, reasons = "unassessed", ["observed_span_shorter_than_five_seconds"]
                else:
                    status = "assessed"
                    if b - a < width:
                        reasons.append("partial_ten_second_window_descriptive_only")
                    sqis = spectral_features(y, fs, config.powerline_frequency)
                    assessed += right - left
                flat = flatline_features(y, fs, config.amplitude_resolution)
                clip = clipping_features(
                    y, fs, config.acquisition_min, config.acquisition_max, config.amplitude_resolution
                )
                sqis.update(
                    {"flat_fraction": flat["flat_fraction"], "clipping_fraction": clip["clipping_fraction"]}
                )
                for category, feature in (
                    ("flatline", flat["flat_fraction"]),
                    ("clipping", clip["clipping_fraction"]),
                ):
                    for segment in feature.components.get("segments", []):
                        local_start = a + round(segment["start"] * fs)
                        local_end = a + round(segment["end"] * fs)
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
                                limitations=feature.notes,
                            )
                        )
                        if len(artifacts) > MAX_INTERVALS_PER_REQUEST:
                            raise ValueError(
                                "Too many artifact intervals; request a smaller sample interval."
                            )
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
        artifacts=artifacts,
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
            "SQIs use each full indicated analysis span, which may extend beyond a requested region; artifact intervals are clipped to the request. Plateaus spanning fixed-window boundaries can be missed.",
        ],
    )
