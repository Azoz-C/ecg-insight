"""Rail plateaus. Unknown rails are explicitly heuristic, never a quality label."""

import numpy as np

from app.quality.common import feature, runs


def clipping_features(raw, fs, low=None, high=None, resolution=None):
    known = low is not None and high is not None
    lo, hi = (low, high) if known else (float(raw.min()), float(raw.max()))
    tolerance = (
        resolution / 2 if resolution else np.finfo(float).eps * max(abs(lo), abs(hi), np.finfo(float).tiny)
    )
    ranges = []
    if hi > lo:
        for rail in (lo, hi):
            ranges.extend((a, b) for a, b in runs(np.abs(raw - rail) <= tolerance) if (b - a) / fs >= 0.2)
    longest = max(((b - a) / fs for a, b in ranges), default=0.0)
    affected = np.zeros(len(raw), dtype=bool)
    for a, b in ranges:
        affected[a:b] = True
    fraction = float(affected.mean())
    components = {
        "clipping_detected": bool(ranges),
        "rails_known": known,
        "lower_rail": lo,
        "upper_rail": hi,
        "minimum_duration_seconds": 0.2,
        "segments": [{"start": a / fs, "end": b / fs} for a, b in ranges],
    }
    notes = [
        "Sustained ≥200 ms follows the saturation-duration concept in Langley 2011; rail testing is an adaptation, not its physical-amplitude rule.",
        "Acquisition limits supplied in analysis amplitude units."
        if known
        else "Heuristic observed-extrema plateaus; true hardware saturation cannot be established without acquisition rails.",
    ]
    return {
        "clipping_fraction": feature(
            fraction, "Sustained plateaus at acquisition rails or observed extrema", notes, components
        ),
        "longest_clipped_run": feature(
            longest, "Longest candidate clipped plateau (seconds)", notes, components
        ),
    }
