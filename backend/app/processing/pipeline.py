import time
from uuid import uuid4

import numpy as np
from scipy import signal

from app.models import Analysis, ProcessingConfig, QualityConfig, Region, Segment, Summary
from app.processing.beats import segment_beats
from app.processing.features import rhythm_metrics
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.preprocessing import prepare_signal
from app.processing.qualified import qualify_analysis, qualify_segment
from app.processing.quality import quality_metrics, recording_quality
from app.processing.rhythm import detect_events
from app.processing.validity import prepared_validity
from app.quality.validity import signal_validity


def analyze(
    raw: np.ndarray,
    fs: float,
    config: ProcessingConfig,
    calibrated: bool,
    quality_config: QualityConfig | None = None,
    data_validity=None,
):
    started = time.perf_counter()
    validity = signal_validity(raw, fs)
    if validity.status == "invalid_input":
        raise ValueError("Invalid ECG input: " + ", ".join(validity.reasons))
    prepared, warnings = prepare_signal(raw, fs)
    stages, coefficients = filter_signal(prepared, fs, config)
    peaks, detector = detect_r_peaks(stages["filtered"], fs)
    rhythm = rhythm_metrics(peaks / fs)
    beats, template, beat_time, morphology = segment_beats(stages["filtered"], peaks, fs)
    quality = recording_quality(raw, fs, config=quality_config)
    if quality.assessment_status != "available":
        warnings.append(quality.label)
    events = detect_events(beats, rhythm, quality)
    if len(peaks) < 3:
        warnings.append("Not enough R-peaks were detected for reliable RR analysis.")
    warnings += [
        "RR statistics are uncorrected for ectopy; SDNN is unavailable without validated NN labeling.",
        "Offline zero-phase filtering may distort recording edges. P/Q/S/T landmarks and QRS width are not reliably detected.",
    ]
    f, p = signal.welch(stages["filtered"], fs=fs, nperseg=min(len(raw), round(fs * 4)))
    _, rp = signal.welch(prepared, fs=fs, nperseg=min(len(raw), round(fs * 4)))
    result = Analysis(
        summary=Summary(
            duration=(len(raw) - 1) / fs,
            sampling_rate=fs,
            samples=len(raw),
            beats=len(peaks),
            mean_hr=rhythm.mean_hr,
            min_hr=rhythm.min_hr,
            max_hr=rhythm.max_hr,
            mean_rr=rhythm.mean_rr,
            quality_score=quality.score,
            quality_label=quality.label,
            flags=len(events),
        ),
        rhythm=rhythm,
        quality=quality,
        beats=beats,
        events=events,
        morphology=morphology,
        processing_config=config,
        revision=str(uuid4()),
        warnings=warnings,
        debug={
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "coefficients": coefficients,
            "detector": detector,
            "raw_statistics": {
                "min": float(np.nanmin(raw)),
                "max": float(np.nanmax(raw)),
                "mean": float(np.nanmean(raw)),
                "std": float(np.nanstd(raw)),
            },
        },
    )
    arrays = {
        "raw": raw,
        "prepared": prepared,
        "quality_analysis_signal": raw.copy(),
        **stages,
        "template": template,
        "beat_time": beat_time,
        "psd_frequency": f,
        "psd_power": p,
        "psd_raw_power": rp,
    }
    result.data_validity = prepared_validity(raw, data_validity)
    result.qualified = qualify_analysis(result, arrays)
    return result, arrays


def analyze_segment(analysis: Analysis, arrays: dict, region: Region, units: str) -> Segment:
    fs = analysis.summary.sampling_rate
    if region.end > analysis.summary.duration + 1e-6 or region.end - region.start < 0.1:
        raise ValueError("Choose at least 100 ms within the recording duration.")
    selected = [b for b in analysis.beats if region.start <= b.timestamp <= region.end]
    rhythm = rhythm_metrics(np.asarray([b.timestamp for b in selected]))
    similarities = [b.morphology_similarity for b in selected if b.morphology_similarity is not None]
    raw = arrays["raw"][int(np.ceil(region.start * fs)) : int(np.floor(region.end * fs)) + 1]
    quality = (
        analysis.quality.model_copy(deep=True)
        if analysis.quality.provenance_status == "historical_not_reassessed"
        else quality_metrics(raw, fs, config=analysis.quality.config)
    )
    events = [e for e in analysis.events if e.start_time <= region.end and e.end_time >= region.start]
    if rhythm.mean_hr is None:
        interpretation = "Insufficient complete RR intervals inside this region to estimate heart rate."
    else:
        interpretation = f"{len(selected)} detected beats; mean instantaneous rate {rhythm.mean_hr:.1f} BPM and mean RR {rhythm.mean_rr:.0f} ms."
    interpretation += f" Input quality: {quality.label}. Individual SQIs do not establish technical acceptability without calibration. Only intervals wholly inside the selection are counted."
    return Segment(
        qualified=qualify_segment(analysis, region),
        **region.model_dump(),
        duration=region.end - region.start,
        beats=len(selected),
        rhythm=rhythm,
        quality=quality,
        events=events,
        r_peaks=[b.timestamp for b in selected],
        morphology_similarity=float(np.mean(similarities)) if similarities else None,
        mean_r_amplitude=float(np.mean([b.r_amplitude for b in selected])) if selected else None,
        interpretation=interpretation,
    )
