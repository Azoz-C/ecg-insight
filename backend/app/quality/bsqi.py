"""Adapted detector-agreement SQI, not an exact reproduction of original bSQI.

Independent WFDB 4.3.1 XQRS (Ricker-wavelet integration) and GQRS
(matched-filter detector port). Source: MIT-LCP/wfdb-python processing/qrs.py.
Jaccard agreement within +/-150 ms; one-to-one maximum-cardinality matching.
"""

import warnings

import numpy as np
import wfdb
from wfdb import processing

from app.quality.common import feature

METHOD = "detector_agreement_sqi: matched / (N_XQRS + N_GQRS - matched), ±150 ms, one-to-one"


def match_beats(a, b, fs, tolerance_seconds=0.15):
    a, b = np.unique(a), np.unique(b)
    i = j = matched = 0
    while i < len(a) and j < len(b):
        delta = (float(a[i]) - float(b[j])) / fs
        if abs(delta) <= tolerance_seconds + np.finfo(float).eps:
            matched += 1
            i += 1
            j += 1
        elif delta < 0:
            i += 1
        else:
            j += 1
    union = len(a) + len(b) - matched
    return matched / union if union else None, matched


def detector_agreement(raw, fs):
    details = {
        "detector_a": "WFDB XQRS",
        "detector_b": "WFDB GQRS",
        "wfdb_version": wfdb.__version__,
        "tolerance_seconds": 0.15,
        "edge_exclusion_seconds": 0.25,
        "preprocessing": "Per-window median centering and standard-deviation scaling for detectors only; each detector applies its own internal filters. No physical units assigned to normalized data.",
    }
    empty = np.array([], dtype=int)
    if len(raw) / fs < 5 or not np.all(np.isfinite(raw)) or np.std(raw) == 0:
        return feature(None, METHOD, ["Requires >=5 seconds of finite, nonconstant input."], details), empty
    normalized = (raw - np.median(raw)) / np.std(raw)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            a = processing.xqrs_detect(normalized, fs=fs, verbose=False)
            b = processing.gqrs_detect(sig=normalized, fs=fs)
        a = a[(a >= 0.25 * fs) & (a < len(raw) - 0.25 * fs)]
        b = b[(b >= 0.25 * fs) & (b < len(raw) - 0.25 * fs)]
        value, matched = match_beats(a, b, fs)
        details.update(n_detector_a=len(a), n_detector_b=len(b), n_matched=matched)
        return feature(
            value,
            METHOD,
            [
                "Agreement is not proof of clean ECG; two detectors can share errors. This pair/normalization differs from eplimited+wqrs in Clifford's work."
            ],
            details,
        ), a
    except (ValueError, IndexError, ZeroDivisionError, OverflowError) as exc:
        return feature(
            None, METHOD, [f"Detector unavailable: {type(exc).__name__}; missing is not good."], details
        ), empty
