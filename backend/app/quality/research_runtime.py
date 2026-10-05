"""Staged research warnings on uploaded ECG; no fitting or training-data access."""

import logging

import numpy as np

from app.models import QualityConfig, QualityWindow, SevereNoiseRegion
from app.quality.inference import RESEARCH_MODELS, frozen_probabilities, research_model_state
from app.quality.validity import model_support, signal_validity

logger = logging.getLogger(__name__)
RESEARCH_INFO = "This quality assessment uses research models trained on different ECG datasets. It is not a clinical diagnostic or certified signal-quality system."
SHORT_NOTE = "Short-recording severe-noise estimate — outside the primary model duration domain."
CLASS_TEXT = {
    1: "Morphology appears suitable for analysis under the research model.",
    2: "QRS detection may remain usable, but detailed morphology may be degraded.",
    3: "The research model indicates that reliable QRS detection may be difficult.",
}


def staged_review(qdb_class, noise_flag):
    if qdb_class == 3:
        return "poor_quality"
    if qdb_class in (1, 2) and noise_flag is True:
        return "requires_review"
    if qdb_class in (1, 2) and noise_flag is False:
        return "no_additional_warning"
    return "unavailable"


def separate_outputs(result):
    """Expose both native results without combining their probabilities or classes."""
    result.qdb_quality = (
        {"class": result.qdb_quality_class, "probabilities": result.qdb_class_probabilities}
        if result.qdb_quality_class is not None
        else None
    )
    result.severe_noise = {
        "probability": result.challenge2017_noise_probability,
        "threshold": result.challenge2017_noise_threshold,
        "flagged": result.challenge2017_noise_flag,
        "model": RESEARCH_MODELS["challenge2017"][0],
        "status": result.severe_noise_status,
    }
    result.review_status = result.combined_review_status


def research_metadata(qdb=None, challenge=None):
    return {
        "research_status": "Research / Experimental",
        "feature_version": "ecg-sqi-v2.0",
        "qdb_model_version": RESEARCH_MODELS["qdb"][0],
        "challenge2017_model_version": RESEARCH_MODELS["challenge2017"][0],
        "qdb_model_sha256": RESEARCH_MODELS["qdb"][1],
        "challenge2017_model_sha256": RESEARCH_MODELS["challenge2017"][1],
        "qdb_status": "available" if qdb else "unavailable",
        "severe_noise_status": "available" if challenge else "unavailable",
        "challenge2017_noise_threshold": challenge["decision_threshold"] if challenge else None,
        "info": RESEARCH_INFO,
        "rule": "QDB Class 3 → poor_quality; Class 1/2 plus a separate severe-noise flag → requires_review; Class 1/2 with no flag → no_additional_warning. Missing results stay unavailable. The warning never changes the native class.",
        "scope": "QDB classes/probabilities apply to local windows. Challenge probabilities apply to regions, not a universal quality score.",
    }


def attach_research_quality(quality, raw, fs):
    # Lazy imports avoid cycles and reuse the unchanged training aggregation helper.
    from app.quality.features import extract_features, observations
    from app.quality.spectral import spectral_features

    quality.validity = signal_validity(raw, fs)
    quality.assessment_status, quality.assessment_reasons = model_support(quality.validity, fs, len(raw))

    qdb = research_model_state("qdb")
    challenge = research_model_state("challenge2017")
    quality.model_metadata = research_metadata(qdb, challenge)
    quality.model_status = "research_experimental"
    quality.method = (
        "Frozen BUT QDB native windows with a separate Challenge 2017 region warning; no universal score."
    )
    quality.label = "Research / Experimental · inspect native quality windows and severe-noise regions"
    quality.score = quality.quality_probability = None
    quality.challenge2017_noise_threshold = challenge["decision_threshold"] if challenge else None
    qconfig = (
        QualityConfig(**qdb["metadata"]["quality_config"])
        if qdb
        else QualityConfig(window_seconds=10, powerline_frequency=50)
    )
    cache = {
        (round(w.start * fs), round(w.end * fs), quality.config.model_dump_json()): w.features
        for w in quality.windows
    }

    def features_at(start, end, config):
        key = (start, end, config.model_dump_json())
        if key not in cache:
            # A mains setting affects only its own SQI. Reuse all other measurements.
            compatible = next(
                (
                    v
                    for (a, b, serialized), v in cache.items()
                    if a == start
                    and b == end
                    and QualityConfig.model_validate_json(serialized).model_dump(
                        exclude={"powerline_frequency"}
                    )
                    == config.model_dump(exclude={"powerline_frequency"})
                ),
                None,
            )
            if compatible is not None:
                cache[key] = {
                    **compatible,
                    "powerline_ratio": spectral_features(raw[start:end], fs, config.powerline_frequency)[
                        "powerline_ratio"
                    ],
                }
            else:
                cache[key] = extract_features(raw[start:end], fs, config)
        return cache[key]

    def numeric(features):
        return {name: f.value if f.available else None for name, f in features.items()}

    # Native QDB outputs always use its frozen configuration, independent of SQI display controls.
    width = round(qconfig.window_seconds * fs)
    for start in range(0, len(raw), width):
        end = min(start + width, len(raw))
        features = features_at(start, end, qconfig)
        window = QualityWindow(
            start=start / fs,
            end=end / fs,
            samples=end - start,
            features=features,
            model_status="research_experimental",
            reasons=observations(features),
            validity=signal_validity(raw[start:end], fs),
        )
        window.assessment_status, window.assessment_reasons = model_support(window.validity, fs, end - start)
        if qdb is not None and window.assessment_status == "available":
            try:
                p = frozen_probabilities(qdb, [numeric(features)])[0]
                window.qdb_quality_class = int(np.argmax(p)) + 1
                window.qdb_class_probabilities = {f"class_{i + 1}": float(value) for i, value in enumerate(p)}
                window.qdb_status = "available" if end - start == width else "limited"
                window.label = f"Signal quality: Class {window.qdb_quality_class}. {CLASS_TEXT[window.qdb_quality_class]}"
                if window.qdb_status == "limited":
                    window.reasons.append("Short QDB window estimate; outside the 10-second training unit.")
            except Exception:
                window.qdb_quality_class = window.qdb_class_probabilities = None
                window.qdb_status = "unavailable"
                logger.warning("Primary research quality inference unavailable.", exc_info=True)
        if window.qdb_quality_class is None:
            window.label = "Primary quality result unavailable."
        quality.qdb_windows.append(window)

    # Keep native windows contained even when sampling frequency is fractional.
    region_width = 3 * width
    for start in range(0, len(raw), region_width):
        end = min(start + region_width, len(raw))
        short = end - start < region_width
        region = SevereNoiseRegion(
            start=start / fs,
            end=end / fs,
            threshold=quality.challenge2017_noise_threshold,
            validity=signal_validity(raw[start:end], fs),
        )
        region.assessment_status, region.assessment_reasons = model_support(region.validity, fs, end - start)
        constituents = [w for w in quality.qdb_windows if w.start >= region.start and w.end <= region.end]
        if any(w.assessment_status != "available" for w in constituents):
            region.assessment_status = "review_required"
            region.assessment_reasons.append("invalid_or_unsupported_constituent_window")
        if challenge is not None and region.assessment_status == "available":
            try:
                from research.challenge2017_data import aggregate_windows, window_ranges

                # Within each region use the exact original, full-coverage 5–10 s partition.
                cconfig = QualityConfig(**challenge["metadata"]["quality_config"])
                ranges = window_ranges(end - start, fs)
                if any(
                    signal_validity(raw[start + a : start + b], fs).status != "available" for a, b in ranges
                ):
                    region.assessment_status = "review_required"
                    region.assessment_reasons.append("invalid_aggregation_window")
                    raise ValueError("Invalid constituent input window")
                values = [numeric(features_at(start + a, start + b, cconfig)) for a, b in ranges]
                region.probability = float(frozen_probabilities(challenge, [aggregate_windows(values)])[0])
                region.flagged = region.probability >= region.threshold
                region.status = "limited_duration" if short else "available"
                region.note = (
                    SHORT_NOTE
                    if short
                    else "Frozen recording-level noisy estimate for this 30-second region."
                )
            except Exception:
                region.probability = region.flagged = None
                logger.warning("Secondary severe-noise region inference unavailable.", exc_info=True)
        if region.probability is None:
            region.note = "Severe-noise check unavailable." + (" " + SHORT_NOTE if short else "")
            region.status = "unavailable"
        quality.severe_noise_regions.append(region)

    for window in quality.qdb_windows:
        region = next(
            (
                r
                for r in quality.severe_noise_regions
                if r.start <= window.start + 1e-9 and r.end >= window.end - 1e-9
            ),
            None,
        )
        if region:
            window.challenge2017_noise_probability = region.probability
            window.challenge2017_noise_threshold = region.threshold
            window.challenge2017_noise_flag = region.flagged
            window.severe_noise_status = region.status
            window.severe_noise_region_start, window.severe_noise_region_end = region.start, region.end
        window.combined_review_status = staged_review(
            window.qdb_quality_class, window.challenge2017_noise_flag
        )
        if window.assessment_status != "available" or (region and region.assessment_status != "available"):
            window.combined_review_status = "requires_review"
        elif window.qdb_quality_class is None or window.challenge2017_noise_flag is None:
            window.assessment_status = "review_required"
            window.assessment_reasons.append("model_evidence_unavailable")
        separate_outputs(window)
    available = [r for r in quality.severe_noise_regions if r.probability is not None]
    quality.severe_noise_analyzed_regions = len(available)
    quality.severe_noise_flagged_regions = sum(r.flagged is True for r in available)
    quality.severe_noise_flagged_fraction = (
        quality.severe_noise_flagged_regions / len(available) if available else None
    )
    quality.severe_noise_limited_regions = sum(
        r.status == "limited_duration" for r in quality.severe_noise_regions
    )
    quality.challenge2017_noise_flag = bool(quality.severe_noise_flagged_regions) if available else None
    quality.severe_noise_status = (
        (
            "partial"
            if any(r.status == "unavailable" for r in quality.severe_noise_regions)
            else "limited_duration"
            if quality.severe_noise_limited_regions
            else "available"
        )
        if available
        else "unavailable"
    )
    if len(quality.severe_noise_regions) == 1:
        quality.challenge2017_noise_probability = quality.severe_noise_regions[0].probability
    if len(quality.qdb_windows) == 1:
        only = quality.qdb_windows[0]
        quality.qdb_quality_class, quality.qdb_class_probabilities = (
            only.qdb_quality_class,
            only.qdb_class_probabilities,
        )
        quality.qdb_status = only.qdb_status
    elif any(w.qdb_quality_class is not None for w in quality.qdb_windows):
        quality.qdb_status = "per_window"
    statuses = [w.combined_review_status for w in quality.qdb_windows]
    quality.combined_review_status = next(
        (s for s in ("poor_quality", "requires_review", "unavailable") if s in statuses),
        "no_additional_warning",
    )
    # No single native class or probability is invented for a multi-window recording.
    quality.classification = quality.combined_review_status
    quality.assessment_coverage_fraction = (
        sum(
            w.samples
            for w in quality.qdb_windows
            if w.qdb_quality_class is not None and w.challenge2017_noise_flag is not None
        )
        / len(raw)
        if len(raw)
        else 0
    )
    if quality.assessment_coverage_fraction < 1:
        quality.assessment_status = (
            "review_required" if quality.assessment_status == "available" else quality.assessment_status
        )
        quality.assessment_reasons.append("incomplete_assessment_coverage")
    if quality.assessment_status != "available":
        quality.label = "Quality assessment requires review: " + ", ".join(quality.assessment_reasons)
    separate_outputs(quality)
    quality.severe_noise.update(
        regions_analyzed=quality.severe_noise_analyzed_regions,
        regions_flagged=quality.severe_noise_flagged_regions,
    )
    return quality
