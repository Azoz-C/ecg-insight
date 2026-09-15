import numpy as np

from app.models import Beat


def segment_beats(ecg: np.ndarray, peaks: np.ndarray, fs: float):
    before, after = round(0.25 * fs), round(0.45 * fs)
    windows, complete = [], []
    for i, peak in enumerate(peaks):
        if peak - before >= 0 and peak + after < len(ecg):
            windows.append(ecg[peak - before : peak + after + 1])
            complete.append(i)
    template = np.mean(windows, axis=0) if windows else np.array([])
    correlations = {}
    if len(windows) >= 3 and np.std(template) > 1e-10:
        for i, window in zip(complete, windows):
            if np.std(window) > 1e-10:
                correlations[i] = float(np.clip(np.corrcoef(window, template)[0, 1], -1, 1))
    beats = []
    for i, peak in enumerate(peaks):
        previous = float((peak - peaks[i - 1]) / fs) if i else None
        following = float((peaks[i + 1] - peak) / fs) if i + 1 < len(peaks) else None
        beats.append(
            Beat(
                index=i + 1,
                sample=int(peak),
                timestamp=float(peak / fs),
                r_amplitude=float(ecg[peak]),
                previous_rr=previous * 1000 if previous is not None else None,
                next_rr=following * 1000 if following is not None else None,
                instantaneous_hr=60 / previous if previous is not None and 0.25 <= previous <= 2.5 else None,
                morphology_similarity=correlations.get(i),
            )
        )
    amplitudes = ecg[peaks] if len(peaks) else np.array([])
    morphology = {
        "complete_beats": len(windows),
        "mean_similarity": float(np.mean(list(correlations.values()))) if correlations else None,
        "r_amplitude_sd": float(np.std(amplitudes, ddof=1)) if len(amplitudes) > 1 else None,
        "landmarks_status": "Not reliably detected",
        "window_before_ms": 250,
        "window_after_ms": 450,
        "method": "Pearson correlation against mean of complete R-aligned beat windows",
    }
    return beats, template, np.arange(-before, after + 1) / fs, morphology
