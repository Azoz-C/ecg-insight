import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d


def detect_r_peaks(ecg: np.ndarray, fs: float) -> tuple[np.ndarray, dict]:
    """Pan–Tompkins-inspired QRS energy detector, offline and polarity independent.

    QRS-band filtering, derivative energy, 120 ms integration, adaptive local
    threshold, 250 ms refractory period, then R-extremum localization.
    This is a research implementation, not the original validated algorithm.
    """
    empty = np.array([], dtype=int)
    if np.ptp(ecg) < 1e-10:
        return empty, {"algorithm": "Pan–Tompkins-inspired", "thresholds": []}
    sos = signal.butter(2, [5, min(18, fs * 0.4)], btype="bandpass", fs=fs, output="sos")
    qrs = signal.sosfiltfilt(sos, ecg)
    energy = uniform_filter1d(np.gradient(qrs) ** 2, size=max(3, round(0.12 * fs)))
    candidates, _ = signal.find_peaks(energy, distance=max(1, round(0.25 * fs)))
    # Adaptive 8-second windows avoid a single artifact setting the threshold for the entire recording.
    thresholds = np.zeros(len(energy))
    records = []
    block = max(1, round(8 * fs))
    for start in range(0, len(energy), block):
        stop = min(len(energy), start + block)
        local = energy[max(0, start - block // 2) : min(len(energy), stop + block // 2)]
        noise = float(np.median(local))
        level = max(noise + 0.25 * (float(np.quantile(local, 0.98)) - noise), np.finfo(float).eps)
        thresholds[start:stop] = level
        records.append({"start": start / fs, "threshold": level})
    chosen = candidates[energy[candidates] > thresholds[candidates]]
    peaks: list[int] = []
    radius = max(1, round(0.10 * fs))
    # Refine in the display-filtered waveform, allowing negative R deflections.
    for candidate in chosen:
        lo, hi = max(0, candidate - radius), min(len(ecg), candidate + radius + 1)
        local_baseline = np.median(
            ecg[max(0, candidate - round(fs * 0.3)) : min(len(ecg), candidate + round(fs * 0.3))]
        )
        peak = lo + int(np.argmax(np.abs(ecg[lo:hi] - local_baseline)))
        if peak < fs * 0.25 or peak > len(ecg) - fs * 0.25:
            continue
        if peaks and peak - peaks[-1] < fs * 0.25:
            if energy[candidate] > energy[peaks[-1]]:
                peaks[-1] = peak
        else:
            peaks.append(peak)
    return np.asarray(peaks, dtype=int), {
        "algorithm": "Pan–Tompkins-inspired (experimental)",
        "thresholds": records,
        "refractory_ms": 250,
        "integration_ms": 120,
    }
