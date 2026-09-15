"""Sustained constant-voltage concept: Langley et al., CinC 2011, 281–284 (>=1s).

Acquisition resolution may define a near-constant range. Without it, only
machine-precision equality is asserted; no unknown-unit physical threshold.
"""

import numpy as np

from app.quality.common import feature


def flatline_features(raw, fs, resolution=None):
    tolerance = (
        resolution
        if resolution is not None
        else np.finfo(float).eps * max(float(np.max(np.abs(raw))), np.finfo(float).tiny)
    )
    plateaus = []
    start = 0
    low = high = raw[0]
    for i in range(1, len(raw)):
        low, high = min(low, raw[i]), max(high, raw[i])
        if high - low > tolerance:
            if i - start >= 2:
                plateaus.append((start, i))
            start = i
            low = high = raw[i]
    if len(raw) - start >= 2:
        plateaus.append((start, len(raw)))
    sustained = [(a, b) for a, b in plateaus if (b - a) / fs >= 1]
    longest = max(((b - a) / fs for a, b in plateaus), default=0.0)
    fraction = sum(b - a for a, b in sustained) / len(raw)
    details = {
        "minimum_duration_seconds": 1.0,
        "range_tolerance": tolerance,
        "number_of_flat_segments": len(sustained),
        "segments": [{"start": a / fs, "end": b / fs} for a, b in sustained],
    }
    notes = [
        "Constant excerpts ≥1 s follow Langley 2011's duration concept. No automatic acceptability label.",
        "Tolerance is known acquisition resolution."
        if resolution
        else "Acquisition resolution unknown: only numerical equality is detectable; small noisy near-flat regions may be missed.",
    ]
    return {
        "flat_fraction": feature(fraction, "Contiguous bounded-range plateaus lasting >=1 s", notes, details),
        "longest_flat_duration_seconds": feature(
            longest,
            "Longest bounded-range run of >=2 samples, including runs shorter than 1 s",
            notes,
            details,
        ),
    }
