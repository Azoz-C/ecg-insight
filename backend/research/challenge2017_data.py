"""Offline, recording-level Challenge 2017 SQI aggregation. No window targets."""

import atexit
import csv
import hashlib
import io
import math
import re
import stat
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

import numpy as np
from scipy.io import loadmat

from app.models import QualityConfig
from app.quality.common import FEATURE_VERSION
from app.quality.features import FEATURE_NAMES, extract_features

DATASET = "PhysioNet_Challenge_2017"
AGGREGATION_VERSION = "challenge2017-record-sqi-v1"
CONFIG = QualityConfig(window_seconds=10, powerline_frequency=None)
SUMMARIES = ("median", "mean", "min", "max", "p10", "p90", "fraction_unavailable")
RECORD_FEATURES = [f"{feature}_{summary}" for feature in FEATURE_NAMES for summary in SUMMARIES]
EXPECTED_LABELS = {"N": 5076, "A": 758, "O": 2415, "~": 279}
_SOURCE = None


def read_reference(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        rows = [row for row in csv.reader(source) if row]
    labels = {}
    for row in rows:
        if len(row) != 2 or not re.fullmatch(r"A\d{5}", row[0]) or row[1] not in EXPECTED_LABELS:
            raise ValueError("Unexpected reference ID, label or column count.")
        if row[0] in labels:
            raise ValueError(f"Duplicate reference ID: {row[0]}")
        labels[row[0]] = row[1]
    return labels


def audit_archive(path):
    """Inspect membership without extracting or trusting arbitrary member paths."""
    with zipfile.ZipFile(path) as source:
        members = source.infolist()
        if len(members) > 30000 or sum(m.file_size for m in members) > 1024**3:
            raise ValueError("Unexpected archive size.")
        names = set()
        for member in members:
            name = member.filename
            posix = PurePosixPath(name.replace("\\", "/"))
            if posix.is_absolute() or ".." in posix.parts or ":" in name:
                raise ValueError("Unsafe archive path.")
            if stat.S_ISLNK(member.external_attr >> 16) or member.flag_bits & 1:
                raise ValueError("Symlinks and encrypted members are not accepted.")
            if name in names or member.file_size > 2_000_000:
                raise ValueError("Duplicate path or unexpected oversized recording.")
            names.add(name)
        headers = {Path(n).stem for n in names if n.endswith(".hea")}
        payloads = {Path(n).stem for n in names if n.endswith(".mat")}
        listed = source.read("training2017/RECORDS").decode().split()
        if len(set(listed)) != len(listed) or set(listed) != headers or headers != payloads:
            raise ValueError("Recording manifest, headers and MAT files must match exactly.")
        return sorted(headers)


def decode_record(source, rid):
    header_name, mat_name = f"training2017/{rid}.hea", f"training2017/{rid}.mat"
    lines = [line.strip() for line in source.read(header_name).decode().splitlines() if line.strip()]
    first, channel = lines[0].split(), lines[1].split()
    fs, count, channels = float(first[2]), int(first[3]), int(first[1])
    if first[0] != rid or channels != 1 or fs <= 0 or count <= 0:
        raise ValueError(f"Unsupported or invalid single-lead header: {rid}")
    if channel[0] != f"{rid}.mat" or channel[1] != "16+24":
        raise ValueError(f"Unexpected waveform encoding: {rid}")
    calibration = re.fullmatch(r"([\d.eE+-]+)(?:\(([\d.eE+-]+)\))?/mV", channel[2])
    if not calibration:
        raise ValueError("Cannot establish physical signal units from the header.")
    gain = float(calibration[1])
    baseline = float(calibration[2]) if calibration[2] is not None else float(channel[4])
    if not np.isfinite([gain, baseline]).all() or gain <= 0:
        raise ValueError("Invalid acquisition gain/baseline.")
    payload = source.read(mat_name)  # ZIP CRC verified at EOF for each read.
    digital = loadmat(io.BytesIO(payload))["val"]
    if digital.shape != (channels, count) or not np.isfinite(digital).all():
        raise ValueError(f"MAT payload/header mismatch or invalid samples: {rid}")
    raw = (digital[0].astype(float) - baseline) / gain
    raw[digital[0] == -32768] = np.nan  # WFDB format-16 missing-sample sentinel.
    waveform_hash = hashlib.sha256(str(fs).encode() + raw.astype("<f8").tobytes()).hexdigest()
    return (
        raw,
        fs,
        {
            "dataset_source": DATASET,
            "recording_id": rid,
            "sampling_rate": fs,
            "duration": count / fs,
            "sample_count": count,
            "channel_count": channels,
            "feature_version": FEATURE_VERSION,
            "aggregation_version": AGGREGATION_VERSION,
            "waveform_sha256": waveform_hash,
            "nonfinite_input_samples": int(np.sum(~np.isfinite(raw))),
        },
    )


def window_ranges(sample_count, fs):
    """Cover the whole recording with equal nonoverlapping windows of 5–10 s.

    ceil(duration/10) equal partitions avoid discarding a short tail or labeling
    any window. Widths differ by at most one sample.
    """
    if sample_count / fs < 5:
        raise ValueError("Recording is too short for the existing SQI engine.")
    count = math.ceil(sample_count / (10 * fs))
    edges = np.linspace(0, sample_count, count + 1, dtype=int)
    ranges = [(int(edges[i]), int(edges[i + 1])) for i in range(count)]
    if any(not 5 <= (end - start) / fs <= 10 for start, end in ranges):
        raise ValueError("Unable to form complete 5–10 second windows.")
    return ranges


def aggregate_windows(windows):
    if not windows:
        raise ValueError("Cannot aggregate an empty recording.")
    result = {}
    for name in FEATURE_NAMES:
        values = np.array([row[name] if row[name] is not None else np.nan for row in windows], dtype=float)
        finite = values[np.isfinite(values)]
        summaries = {
            "median": float(np.median(finite)) if len(finite) else None,
            "mean": float(np.mean(finite)) if len(finite) else None,
            "min": float(np.min(finite)) if len(finite) else None,
            "max": float(np.max(finite)) if len(finite) else None,
            "p10": float(np.quantile(finite, 0.1, method="linear")) if len(finite) else None,
            "p90": float(np.quantile(finite, 0.9, method="linear")) if len(finite) else None,
            "fraction_unavailable": 1 - len(finite) / len(windows),
        }
        result.update({f"{name}_{key}": value for key, value in summaries.items()})
    return result


def initialize_worker(archive_path):
    global _SOURCE
    _SOURCE = zipfile.ZipFile(archive_path)
    atexit.register(_SOURCE.close)


def recording_features(rid):
    # No reference label is passed into a feature worker.
    raw, fs, metadata = decode_record(_SOURCE, rid)
    windows = []
    for start, end in window_ranges(len(raw), fs):
        values = extract_features(raw[start:end], fs, CONFIG)
        window = {
            "recording_id": rid,
            "start_sample": start,
            "end_sample": end,
            "sampling_rate": fs,
            "feature_version": FEATURE_VERSION,
        }
        window.update(
            {name: values[name].value if values[name].available else None for name in FEATURE_NAMES}
        )
        windows.append(window)
    return {**metadata, "window_count": len(windows), **aggregate_windows(windows)}, windows


def label_counts(labels):
    counts = Counter(labels)
    return {label: counts[label] for label in ("N", "A", "O", "~")}
