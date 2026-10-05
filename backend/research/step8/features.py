"""Prespecified C additions and custodian-only detector/template diagnostics.

Definitions follow the frozen detector normalization and morphology construction.
They do not modify historical SQIs or imply that detector agreement proves quality.
"""

import warnings

import numpy as np
from scipy import signal
from wfdb import processing

from app.quality.bsqi import match_beats
from app.quality.validity import signal_validity

B_FEATURES = [
    "spectral_sqi",
    "detector_agreement_sqi",
    "template_correlation_mean",
    "clifford_bas_sqi",
    "kurtosis_sqi",
]
ADDITIONS = ["matched_candidates_per_second", "valid_template_candidate_fraction", "template_correlation_p10"]
FEATURE_VERSION = "step8-bc-v1"


def template_diagnostics(raw, fs, candidates):
    result = {
        "valid_template_candidate_fraction": None,
        "template_correlation_p10": None,
        "correlations": [],
        "excluded_candidates": [],
        "retained_candidates": [],
        "template_available": False,
    }
    if not len(candidates) or len(raw) / fs < 5 or not np.isfinite(raw).all():
        return result
    filtered = signal.sosfiltfilt(signal.butter(2, 1, btype="highpass", fs=fs, output="sos"), raw)
    radius, pre, post = round(0.08 * fs), round(0.25 * fs), round(0.45 * fs)
    windows = []
    complete = []
    for peak in candidates:
        a, b = max(0, int(peak) - radius), min(len(raw), int(peak) + radius + 1)
        if a >= b:
            result["excluded_candidates"].append({"sample": int(peak), "reason": "out_of_bounds"})
            continue
        aligned = a + int(np.argmax(np.abs(filtered[a:b])))
        if aligned - pre < 0 or aligned + post >= len(raw):
            result["excluded_candidates"].append({"sample": int(peak), "reason": "incomplete_template"})
            continue
        window = filtered[aligned - pre : aligned + post + 1]
        complete.append(window)
        if np.std(window) > 0:
            windows.append(window)
            result["retained_candidates"].append(int(peak))
        else:
            result["excluded_candidates"].append({"sample": int(peak), "reason": "constant_template"})
    result["valid_template_candidate_fraction"] = len(windows) / len(candidates)
    # Frozen construction uses all complete windows for the pointwise median.
    if len(complete) >= 3:
        template = np.median(complete, axis=0)
        if np.std(template) > 0:
            correlations = [float(np.corrcoef(w, template)[0, 1]) for w in windows]
            correlations = [r for r in correlations if np.isfinite(r)]
            result["correlations"] = correlations
            result["template_available"] = bool(correlations)
            result["template_correlation_p10"] = (
                float(np.quantile(correlations, 0.1)) if correlations else None
            )
    return result


def diagnostics(raw, fs):
    raw = np.asarray(raw)
    validity = signal_validity(raw, fs)
    result = {
        "feature_version": FEATURE_VERSION,
        "validity": validity.model_dump(),
        "detector_a": [],
        "detector_b": [],
        "matched_count": None,
        **dict.fromkeys(ADDITIONS),
        "cause": "unresolved",
        "cause_review": None,
    }
    if validity.status != "available" or len(raw) != round(10 * fs):
        result["reason"] = "invalid_or_unsupported_input"
        return result
    normalized = (raw - np.median(raw)) / np.std(raw)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            a = processing.xqrs_detect(normalized, fs=fs, verbose=False)
            b = processing.gqrs_detect(sig=normalized, fs=fs)
        a = a[(a >= 0.25 * fs) & (a < len(raw) - 0.25 * fs)]
        b = b[(b >= 0.25 * fs) & (b < len(raw) - 0.25 * fs)]
        _, matched = match_beats(a, b, fs)
        result.update(
            detector_a=a.tolist(),
            detector_b=b.tolist(),
            matched_count=matched,
            matched_candidates_per_second=matched / (len(raw) / fs),
        )
        result.update(template_diagnostics(raw, fs, a))
    except (ValueError, IndexError, ZeroDivisionError, OverflowError) as exc:
        result["reason"] = "detector_or_template_unavailable_" + type(exc).__name__
    result["missingness"] = {key: result[key] is None for key in ADDITIONS}
    return result


def extract_manifest_features(rows, waveforms):
    """Compute frozen B definitions and prespecified C additions, without fitting."""
    from app.models import QualityConfig
    from app.quality.features import extract_features
    from research.stage7a3_features import clifford_bas_sqi
    from research.step8.contracts import fingerprint, require, validate_manifest
    from research.step8.review import waveform_hash

    validate_manifest(rows)
    output = []
    for row in rows:
        raw = np.asarray(waveforms[row["case_id"]])
        fs = row["sampling_rate"]
        require(
            waveform_hash(raw) == row["waveform_sha256"]
            and len(raw) == row["end_sample"] - row["start_sample"],
            "feature_waveform_integrity_failure",
        )
        validity = signal_validity(raw, fs)
        features = extract_features(raw, fs, QualityConfig(window_seconds=10, powerline_frequency=50))
        values = {
            k: features[k].value if features[k].available else None
            for k in B_FEATURES
            if k != "clifford_bas_sqi"
        }
        values["clifford_bas_sqi"] = clifford_bas_sqi(raw, fs).value
        extra = diagnostics(raw, fs)
        values.update({k: extra[k] for k in ADDITIONS})
        output.append(
            {
                **row,
                "features": values,
                "feature_version": FEATURE_VERSION,
                "validity_status": validity.status,
                "feature_provenance": {
                    "waveform_sha256": row["waveform_sha256"],
                    "values_sha256": fingerprint(values),
                    "config": {"window_seconds": 10, "powerline_frequency": 50},
                },
                "missingness": ",".join(k for k, v in values.items() if v is None) or "complete",
            }
        )
    return output
