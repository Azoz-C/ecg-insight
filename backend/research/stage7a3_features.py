"""Research-only Clifford-style basSQI; no runtime registration or resampling."""

from itertools import pairwise

import numpy as np
from scipy import signal

from app.quality.common import feature
from app.quality.spectral import band_power

METHOD = "Clifford-style basSQI using the repository's existing Welch PSD integration"


def clifford_bas_sqi(raw, fs):
    """1-P(0,1 Hz)/P(0,40 Hz), on native-rate calibrated input, without clipping."""
    notes = [
        "Research only; not bit-for-bit original Clifford implementation.",
        "Native rate; no resampling or high-pass correction before PSD.",
        "Constant detrending removes DC; higher means less relative baseline contamination.",
    ]
    try:
        values = np.asarray(raw)
        rate = float(fs)
        if (
            values.ndim != 1
            or values.dtype.kind not in "iuf"
            or not len(values)
            or not np.isfinite(rate)
            or rate < 80
            or not np.isfinite(4 * rate)
        ):
            return feature(None, METHOD, notes + ["Invalid input/timebase or Nyquist below 40 Hz."])
        values = values.astype(float)
        if not np.isfinite(values).all() or len(values) / rate < 5:
            return feature(None, METHOD, notes + ["Requires finite input of at least five seconds."])
        # Exact constants are no-information inputs, even if floating subtraction
        # in a PSD implementation leaves a tiny residual rather than exact zero.
        if np.all(values == values[0]):
            return feature(None, METHOD, notes + ["Constant input: no detrended reference power."])
        n = min(len(values), round(4 * rate))
        n -= n % 2
        frequency, density = signal.welch(
            values,
            fs=rate,
            window="hann",
            nperseg=n,
            noverlap=n // 2,
            detrend="constant",
            scaling="density",
        )
        low = band_power(frequency, density, 0, 1)
        reference = band_power(frequency, density, 0, 40)
        details = {"low_power": low, "reference_power": reference, "sampling_rate": rate}
        if reference is None or not np.isfinite(reference) or reference <= 0 or low is None:
            return feature(None, METHOD, notes + ["No finite positive reference power."], details)
        value = 1 - low / reference
        if np.isfinite(value) and (value < -1e-12 or value > 1 + 1e-12):
            raise ArithmeticError("Meaningful basSQI excursion outside [0,1]; investigate before fitting")
        return feature(value, METHOD, notes, details)
    except (TypeError, ValueError, OverflowError):
        return feature(None, METHOD, notes + ["Invalid numeric input."])


def synthetic_sanity_results():
    """Deterministic, dataset-free prerequisites for the Step-7A.3a run."""
    rate = 1000
    t = np.arange(10 * rate) / rate
    low = clifford_bas_sqi(np.sin(2 * np.pi * 0.5 * t), rate)
    high = clifford_bas_sqi(np.sin(2 * np.pi * 10 * t), rate)
    mixture = [
        clifford_bas_sqi(np.sin(2 * np.pi * 10 * t) + a * np.sin(2 * np.pi * 0.5 * t), rate).value
        for a in [0, 0.25, 0.5, 1, 2, 4]
    ]
    rates = {}
    for fs in [125, 250, 1000]:
        times = np.arange(10 * fs) / fs
        rates[str(fs)] = clifford_bas_sqi(
            np.sin(2 * np.pi * 10 * times) + np.sin(2 * np.pi * 0.5 * times), fs
        ).value
    assert low.available and low.value < 0.05
    assert high.available and high.value > 0.99
    assert all(a > b for a, b in pairwise(mixture))
    assert not clifford_bas_sqi(np.full(10000, 3.0), rate).available
    assert not clifford_bas_sqi(np.r_[np.nan, np.ones(9999)], rate).available
    assert not clifford_bas_sqi(np.r_[np.inf, np.ones(9999)], rate).available
    assert not clifford_bas_sqi(np.arange(4000), rate).available
    assert max(rates.values()) - min(rates.values()) < 0.01
    return {
        "pure_0_5hz": low.value,
        "pure_10hz": high.value,
        "mixture_amplitudes": [0, 0.25, 0.5, 1, 2, 4],
        "mixture_bas_sqi": mixture,
        "same_physical_mixture_by_rate": rates,
        "constant_nonfinite_short_unavailable": True,
        "all_passed": True,
    }
