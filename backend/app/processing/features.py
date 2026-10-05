import numpy as np

from app.models import RhythmMetrics


def rhythm_metrics(peak_times: np.ndarray) -> RhythmMetrics:
    rr = np.diff(peak_times)
    return rhythm_from_intervals(rr, peak_times[1:])


def rhythm_from_intervals(rr: np.ndarray, rr_times: np.ndarray) -> RhythmMetrics:
    """Existing formulas on an explicitly constructed RR series (seconds)."""
    valid = (rr >= 0.25) & (rr <= 2.5)
    accepted = rr[valid]
    base = {
        "rr_ms": (rr * 1000).tolist(),
        "rr_times": rr_times.tolist(),
        "rr_valid": valid.tolist(),
        "instantaneous_hr": [float(60 / r) if ok else None for r, ok in zip(rr, valid)],
        "valid_intervals": int(valid.sum()),
        "excluded_intervals": int((~valid).sum()),
    }
    if not len(accepted):
        return RhythmMetrics(**base)
    # Do not bridge excluded intervals when calculating successive differences.
    pairs = valid[:-1] & valid[1:]
    successive = np.diff(rr)[pairs]
    median = float(np.median(accepted))
    sd = float(np.std(accepted, ddof=1)) if len(accepted) > 1 else None
    return RhythmMetrics(
        **base,
        mean_hr=float(np.mean(60 / accepted)),
        median_hr=float(np.median(60 / accepted)),
        min_hr=float(np.min(60 / accepted)),
        max_hr=float(np.max(60 / accepted)),
        mean_rr=float(np.mean(accepted) * 1000),
        median_rr=median * 1000,
        sdrr=sd * 1000 if sd is not None else None,
        sdnn=None,  # No validated normal-to-normal classification is available.
        rmssd=float(np.sqrt(np.mean(successive**2)) * 1000) if len(successive) else None,
        cv=sd / float(np.mean(accepted)) if sd is not None else None,
        short_intervals=int(np.sum(rr < median * 0.75)),
        long_intervals=int(np.sum(rr > median * 1.25)),
    )
