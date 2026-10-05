"""Independent, versioned input SQIs; never a hand-written quality score."""

import numpy as np
from scipy import stats

from app.models import Quality, QualityConfig, QualityWindow
from app.quality.bsqi import detector_agreement
from app.quality.clipping import clipping_features
from app.quality.common import feature
from app.quality.flatline import flatline_features
from app.quality.morphology import morphology_features
from app.quality.spectral import spectral_features
from app.quality.validity import model_support, signal_validity

FEATURE_NAMES = [
    "detector_agreement_sqi",
    "spectral_sqi",
    "baseline_wander_ratio",
    "powerline_ratio",
    "skewness_sqi",
    "kurtosis_sqi",
    "flat_fraction",
    "longest_flat_duration_seconds",
    "clipping_fraction",
    "longest_clipped_run",
    "template_correlation_median",
    "template_correlation_mean",
    "low_template_correlation_fraction",
]


def extract_features(raw, fs, config=None):
    config = config or QualityConfig()
    raw = np.asarray(raw, dtype=float)
    if not len(raw) or not np.all(np.isfinite(raw)):
        return {
            k: feature(
                None,
                "Input ECG window",
                [
                    "Window contains missing/nonfinite input samples; not silently replaced by zero or filtered estimates."
                ],
            )
            for k in FEATURE_NAMES
        }
    agreement, peaks = detector_agreement(raw, fs)
    result = {
        "detector_agreement_sqi": agreement,
        **spectral_features(raw, fs, config.powerline_frequency),
        **flatline_features(raw, fs, config.amplitude_resolution),
        **clipping_features(
            raw, fs, config.acquisition_min, config.acquisition_max, config.amplitude_resolution
        ),
        **morphology_features(raw, fs, peaks),
    }
    variable = np.std(raw) > 0 and len(raw) / fs >= 5
    result["skewness_sqi"] = feature(
        stats.skew(raw, bias=True) if variable else None,
        "sSQI: population third standardized moment, scipy.stats.skew(bias=True)",
        ["Input-window distribution; no good/bad threshold. Requires finite nonconstant >=5 s input."],
    )
    result["kurtosis_sqi"] = feature(
        stats.kurtosis(raw, fisher=False, bias=True) if variable else None,
        "kSQI: population fourth standardized moment, scipy.stats.kurtosis(fisher=False, bias=True)",
        ["Pearson kurtosis, not excess kurtosis. No good/bad threshold."],
    )
    return result


def observations(features):
    notes = []
    flat, clip = features["flat_fraction"], features["clipping_fraction"]
    if flat.available and flat.value > 0:
        notes.append(f"Sustained flat segments: {flat.value:.1%} of this window (>=1 s runs).")
    if clip.available and clip.value > 0:
        qualifier = "Acquisition-rail" if clip.components.get("rails_known") else "Possible observed-extrema"
        notes.append(f"{qualifier} saturation: {clip.value:.1%} in sustained >=200 ms plateaus.")
    agreement = features["detector_agreement_sqi"]
    if agreement.available and agreement.value < 1:
        notes.append(f"QRS detector disagreement: agreement {agreement.value:.1%}; not proof of noise.")
    return notes


def recording_quality(raw, fs, calibrated=False, similarities=None, config=None):
    config = config or QualityConfig()
    validity = signal_validity(raw, fs)
    if validity.status == "invalid_input" or validity.samples < 4:
        return Quality(
            config=config,
            validity=validity,
            assessment_status="review_required",
            assessment_reasons=validity.reasons,
            combined_review_status="requires_review",
            review_status="requires_review",
            classification="requires_review",
            label="Quality assessment unavailable; review required.",
            features={k: feature(None, "Input validity check") for k in FEATURE_NAMES},
        )
    raw = np.asarray(raw, dtype=float)
    from app.quality.research_runtime import attach_research_quality

    if not 50 <= fs <= 10000:
        return Quality(
            config=config,
            validity=validity,
            assessment_status="unsupported",
            assessment_reasons=["unsupported_sampling_rate"],
            combined_review_status="requires_review",
            review_status="requires_review",
            classification="requires_review",
            label="Unsupported sampling rate; review required.",
            features={k: feature(None, "Model support check") for k in FEATURE_NAMES},
        )

    status, metadata = "research_experimental", {}
    windows = []
    width = round(config.window_seconds * fs)
    for start in range(0, len(raw), width):
        end = min(start + width, len(raw))
        values = extract_features(raw[start:end], fs, config)
        local_validity = signal_validity(raw[start:end], fs)
        support, support_reasons = model_support(local_validity, fs, end - start)
        windows.append(
            QualityWindow(
                start=start / fs,
                end=end / fs,
                samples=end - start,
                features=values,
                validity=local_validity,
                assessment_status=support,
                assessment_reasons=support_reasons,
                reasons=observations(values),
                model_status=status,
                label="Descriptive SQIs; native model outputs are reported separately.",
            )
        )
    # Recording feature summaries are descriptive medians across independent windows,
    # with explicit availability counts. They are not fed to a window-trained classifier.
    aggregate = {}
    for key in FEATURE_NAMES:
        values = [w.features[key].value for w in windows if w.features[key].available]
        aggregate[key] = feature(
            np.median(values) if values else None,
            "Median of available independent-window feature values",
            ["Inspect local windows; a median can conceal a short contaminated region."],
            {"available_windows": len(values), "total_windows": len(windows)},
        )
    # Sustained runs can cross a window boundary. Summarize runs once on raw input.
    if np.all(np.isfinite(raw)):
        aggregate.update(flatline_features(raw, fs, config.amplitude_resolution))
        aggregate.update(
            clipping_features(
                raw, fs, config.acquisition_min, config.acquisition_max, config.amplitude_resolution
            )
        )
    quality = Quality(
        validity=validity,
        config=config,
        features=aggregate,
        windows=windows,
        model_status=status,
        model_metadata=metadata,
        label="Research quality windows",
        coverage_fraction=sum(w.samples for w in windows if w.features["spectral_sqi"].available) / len(raw),
        reasons=observations(aggregate),
        amplitude_check_available=False,
    )
    return attach_research_quality(quality, raw, fs)


def quality_metrics(raw, fs, calibrated=False, similarities=None, config=None):
    """Compatibility entry point; legacy similarities and calibrated flag never impose penalties."""
    return recording_quality(raw, fs, calibrated, similarities, config)
