import numpy as np
from scipy import signal

from app.quality.common import feature


def morphology_features(raw, fs, peaks):
    method = "1 Hz order-2 zero-phase high-pass for morphology only; R alignment ±80 ms refinement, -250/+450 ms windows; Pearson r to pointwise median template"
    notes = [
        "Adapted robust template-consistency feature. True rhythm/morphology variation can lower correlation without noise. Not an acceptability classification."
    ]
    correlations = []
    if len(raw) / fs >= 5 and np.all(np.isfinite(raw)) and len(peaks) >= 3:
        filtered = signal.sosfiltfilt(signal.butter(2, 1, btype="highpass", fs=fs, output="sos"), raw)
        radius, pre, post = round(0.08 * fs), round(0.25 * fs), round(0.45 * fs)
        windows = []
        for peak in peaks:
            a, b = max(0, peak - radius), min(len(raw), peak + radius + 1)
            aligned = a + int(np.argmax(np.abs(filtered[a:b])))
            if aligned - pre >= 0 and aligned + post < len(raw):
                windows.append(filtered[aligned - pre : aligned + post + 1])
        if len(windows) >= 3:
            template = np.median(windows, axis=0)
            if np.std(template) > 0:
                correlations = [float(np.corrcoef(w, template)[0, 1]) for w in windows if np.std(w) > 0]
    correlations = [r for r in correlations if np.isfinite(r)]
    details = {"complete_beats": len(correlations), "template": "pointwise median", "minimum_beats": 3}
    return {
        "template_correlation_median": feature(
            np.median(correlations) if correlations else None, method, notes, details
        ),
        "template_correlation_mean": feature(
            np.mean(correlations) if correlations else None, method, notes, details
        ),
        "low_template_correlation_fraction": feature(
            None,
            method,
            ["No validated low-correlation boundary is configured; no arbitrary cutoff is applied."],
        ),
    }
