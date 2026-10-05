"""File inspection and confirmed import. No ECG/channel/rate/unit inference from shape."""

import re

import numpy as np
import pandas as pd

from app.api_models import ColumnInspection, UploadInspection
from app.models import ConfirmedImport, ImportConfiguration
from app.processing.preprocessing import prepare_signal, sampling_rate
from app.processing.validity import source_validity

TIME_FACTORS = {"s": 1, "ms": 0.001, "us": 0.000001}


def explicit_time_unit(name: str) -> str | None:
    normalized = re.sub(r"[\s()\[\]_-]+", "_", name.lower()).strip("_")
    for unit, names in {
        "us": ("us", "microseconds"),
        "ms": ("ms", "milliseconds"),
        "s": ("s", "seconds", "sec"),
    }.items():
        if normalized in names or any(normalized.endswith("_" + n) for n in names):
            return unit
    return None


def inspect_table(frame: pd.DataFrame, upload_id: str, filename: str, preview_fs: float | None = None):
    details = []
    for name in frame:
        values = pd.to_numeric(frame[name], errors="coerce").to_numpy(dtype=float)
        finite = np.isfinite(values)
        numeric_count = int(finite.sum())
        numeric = numeric_count >= 3 and numeric_count / len(values) >= 0.5
        missing = int(frame[name].isna().sum())
        minimum = float(values[finite].min()) if numeric_count else None
        maximum = float(values[finite].max()) if numeric_count else None
        differences = np.diff(values)
        monotonic = bool(finite.all() and len(values) >= 3 and np.all(differences > 0))
        duplicates = int(numeric_count - len(np.unique(values[finite])))
        median = irregularity = span = None
        warnings = []
        if monotonic:
            rate, irregularity = sampling_rate(values)
            median = 1 / rate
            span = float(values[-1] - values[0])
        unit = explicit_time_unit(name)
        time_named = (
            bool(re.search(r"time|timestamp|seconds", name, re.IGNORECASE))
            or name.lower() == "t"
            or unit is not None
        )
        candidate = monotonic and irregularity <= 0.01
        if numeric_count < len(values):
            warnings.append(f"{len(values) - numeric_count:,} missing or nonnumeric samples.")
        if numeric and minimum == maximum:
            warnings.append("Constant/flat signal; ECG features may be unavailable.")
        if time_named or monotonic:
            if duplicates:
                warnings.append("Duplicate timestamps detected if this column is used as time.")
            if not monotonic:
                warnings.append("This column is not a complete, strictly increasing time series.")
            elif irregularity > 0.01:
                warnings.append(
                    "Irregular sampling detected. Please confirm the sampling rate; resample timestamps before analysis."
                )
        # Extrema per bin preserve narrow ECG spikes; no detection is run during inspection.
        count = min(len(values), round(preview_fs * 8) if preview_fs else 1000)
        indices = {0, count - 1}
        for group in np.array_split(np.arange(count), min(200, count)):
            valid = group[finite[group]]
            if len(valid):
                indices.update((int(valid[np.argmin(values[valid])]), int(valid[np.argmax(values[valid])])))
            invalid = group[~finite[group]]
            if len(invalid):
                indices.add(int(invalid[0]))
        ordered = sorted(indices)
        details.append(
            ColumnInspection(
                name=name,
                numeric=numeric,
                numeric_samples=numeric_count,
                missing_values=missing,
                nonnumeric_values=len(values) - numeric_count - missing,
                minimum=minimum,
                maximum=maximum,
                monotonic=monotonic,
                duplicate_timestamps=duplicates,
                median_interval=median,
                irregularity=irregularity,
                timestamp_span=span,
                suggested_time_unit=unit,
                time_candidate=candidate,
                warnings=warnings,
                preview_indices=ordered,
                preview_values=[float(values[i]) if finite[i] else None for i in ordered],
            )
        )
    candidates = [c for c in details if c.time_candidate]
    named = [c for c in candidates if re.search(r"time|timestamp|seconds", c.name, re.IGNORECASE)]
    suggested = named[0] if len(named) == 1 else candidates[0] if len(candidates) == 1 else None
    estimate = None
    if suggested and suggested.suggested_time_unit:
        estimate = 1 / (suggested.median_interval * TIME_FACTORS[suggested.suggested_time_unit])
    return UploadInspection(
        upload_id=upload_id,
        filename=filename,
        rows=len(frame),
        columns=list(frame.columns),
        numeric_columns=[c.name for c in details if c.numeric],
        suggested_time_column=suggested.name if suggested else None,
        suggested_time_unit=suggested.suggested_time_unit if suggested else None,
        estimated_sampling_rate=estimate,
        preview=[],
        column_details=details,
    )


def configure_import(frame: pd.DataFrame, payload: ImportConfiguration):
    if payload.signal_column not in frame or (payload.time_column and payload.time_column not in frame):
        raise ValueError("The selected column does not exist.")
    if payload.signal_column == payload.time_column:
        raise ValueError("Select different time and ECG columns.")
    raw = pd.to_numeric(frame[payload.signal_column], errors="coerce").to_numpy(dtype=float)
    provenance = source_validity(
        raw, payload.signal_column, frame.attrs.get("missing_markers", {}).get(payload.signal_column)
    )
    fs = payload.sampling_rate
    notes = []
    source = "user_entered"
    timestamp_duration = None
    duration = len(raw) / fs
    if payload.time_column:
        if payload.time_unit is None:
            raise ValueError("Confirm time units before using a timestamp column.")
        time = pd.to_numeric(frame[payload.time_column], errors="coerce").to_numpy(dtype=float)
        time = time * TIME_FACTORS[payload.time_unit]
        detected, irregularity = sampling_rate(time)
        if irregularity > 0.01:
            raise ValueError(
                "Irregular sampling exceeds 1%. Resample the source onto a uniform time grid before import; manual rate override does not repair irregular timestamps."
            )
        timestamp_duration = float(time[-1] - time[0])
        if not payload.override_sampling_rate:
            if abs(fs - detected) / detected > 0.001:
                raise ValueError(
                    "Sampling rate differs from timestamps. Confirm the detected rate or explicitly enable manual override."
                )
            fs = detected
            source = "timestamp_detected"
            duration = timestamp_duration
        else:
            notes.append(
                f"Manual rate override: {fs:g} Hz instead of timestamp-derived {detected:g} Hz. Display time and duration use the override; original timestamp span is {timestamp_duration:g} s."
            )
        if irregularity > 0.0001:
            notes.append(
                f"Timestamp jitter {irregularity * 100:.3f}% accepted; a uniform grid at {fs:g} Hz is used without resampling."
            )
    if not 50 <= fs <= 10000:
        raise ValueError("This ECG processing pipeline supports 50–10,000 Hz. Check the rate and time units.")
    # Validate BEFORE filtering or peak detection. Preserve source samples in raw.
    prepare_signal(raw, fs)
    units = payload.units
    if payload.units == "µV":
        raw = raw * 0.001
        units = "mV"
    elif payload.units == "V":
        raw = raw * 1000
        units = "mV"
    elif payload.units == "ADC counts" and payload.adc_mv_per_count:
        raw = (raw - payload.adc_offset) * payload.adc_mv_per_count
        units = "mV"
    notes.append(f"Source amplitude unit: {payload.units}; analysis unit: {units}.")
    confirmed = ConfirmedImport(
        source_validity=provenance,
        selected_signal_column=payload.signal_column,
        selected_time_column=payload.time_column,
        sampling_rate=fs,
        sampling_rate_source=source,
        signal_units=payload.units,
        time_units=payload.time_unit if payload.time_column else None,
        adc_mv_per_count=payload.adc_mv_per_count if payload.units == "ADC counts" else None,
        adc_offset=payload.adc_offset if payload.units == "ADC counts" else 0,
        timestamp_duration=timestamp_duration,
        duration=duration,
    )
    return raw, units, notes, confirmed
