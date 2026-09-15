"""Welch features of INPUT ECG. Spectral ratios are adaptations, not cutoffs/classifications."""

import numpy as np
from scipy import signal

from app.quality.common import feature


def band_power(frequency, density, low, high):
    # Interpolate band boundaries, then integrate density (amplitude²/Hz) over Hz.
    if high > frequency[-1] or high <= low:
        return None
    interior = (frequency > low) & (frequency < high)
    x = np.r_[low, frequency[interior], high]
    y = np.r_[np.interp(low, frequency, density), density[interior], np.interp(high, frequency, density)]
    return float(np.trapezoid(y, x))


def spectral_features(raw, fs, mains=None):
    method = (
        "Welch: input ECG, constant detrend, periodic Hann, 4-second segments, 50% overlap; integrated PSD"
    )
    if len(raw) / fs < 5 or not np.all(np.isfinite(raw)):
        return {
            k: feature(None, method, ["Requires >=5 seconds of finite input."])
            for k in ("spectral_sqi", "baseline_wander_ratio", "powerline_ratio")
        }
    n = min(len(raw), round(4 * fs))
    n -= n % 2  # Keep an explicit Nyquist bin for noninteger sampling rates.
    f, p = signal.welch(
        raw, fs=fs, window="hann", nperseg=n, noverlap=n // 2, detrend="constant", scaling="density"
    )
    upper = min(100.0, fs / 2)
    total = band_power(f, p, 0, upper)
    reference = band_power(f, p, 0, min(62.5, fs / 2))
    qrs = band_power(f, p, 5, 20)
    baseline = band_power(f, p, 0, 0.5)
    ratio = lambda numerator, denominator: (
        numerator / denominator if numerator is not None and denominator and denominator > 0 else None
    )
    result = {
        "spectral_sqi": feature(
            ratio(qrs, reference),
            method + "; P(5–20 Hz)/P(0–min(62.5, Nyquist))",
            [
                "Adaptation of Clifford relative QRS-band fSQI concept; raw input and Nyquist-dependent denominator differ from original preprocessing. No good/bad threshold."
            ],
            {
                "qrs_band_power": qrs,
                "total_relevant_power": reference,
                "reference_upper_hz": min(62.5, fs / 2),
            },
        ),
        "baseline_wander_ratio": feature(
            ratio(baseline, total),
            method + "; P(0–0.5 Hz)/P(0–min(100, Nyquist))",
            [
                "Descriptive baseline feature, not a reproduced named SQI. DC offsets are removed; no high-pass filter. Sub-0.25 Hz resolution is limited."
            ],
            {"low_frequency_power": baseline, "reference_power": total, "reference_upper_hz": upper},
        ),
    }
    if mains is None or mains + 1 > fs / 2:
        result["powerline_ratio"] = feature(
            None,
            method,
            ["Select 50 or 60 Hz explicitly; entire ±1 Hz band must be below Nyquist."],
            {"powerline_frequency": mains},
        )
    else:
        power = band_power(f, p, mains - 1, mains + 1)
        result["powerline_ratio"] = feature(
            ratio(power, total),
            method + "; P(mains±1 Hz)/P(0–min(100, Nyquist))",
            [
                "Descriptive ±1 Hz band adaptation; physiological power may overlap. Evaluated before notch filtering; no calibrated threshold."
            ],
            {"powerline_frequency": mains, "powerline_power": power, "reference_power": total},
        )
    return result
