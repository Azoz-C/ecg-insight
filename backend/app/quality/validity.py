"""Mathematical checks on original samples, independent of learned quality/duration.

Exact equality is intentional: no amplitude threshold rejects a small real signal.
This component has no research, filtering, detector, or sklearn dependency.
"""

import numpy as np

from app.models import SignalValidity


def signal_validity(samples, fs, timestamps=None):
    def result(status, reason, count=0, finite=0):
        return SignalValidity(
            status=status,
            reasons=[reason],
            samples=count,
            finite_samples=finite,
            finite_fraction=finite / count if count else 0,
        )

    try:
        x = np.asarray(samples)
        if not np.isscalar(fs) or np.asarray(fs).dtype.kind not in "iuf":
            return result("invalid_input", "invalid_sampling_rate")
        rate = float(fs)
    except (TypeError, ValueError, OverflowError):
        return result("invalid_input", "invalid_numeric_input")
    if isinstance(fs, (bool, np.bool_)) or not np.isfinite(rate) or rate <= 0:
        return result("invalid_input", "invalid_sampling_rate")
    if x.ndim != 1 or x.dtype.kind not in "iuf":
        return result("invalid_input", "expected_real_numeric_vector")
    n = len(x)
    finite = int(np.isfinite(x).sum())
    if timestamps is not None:
        try:
            t = np.asarray(timestamps, dtype=float)
            tolerance = 8 * np.finfo(float).eps * max(1, float(np.max(np.abs(t))), 1 / rate)
            if (
                t.ndim != 1
                or len(t) != n
                or not np.isfinite(t).all()
                or not ((np.diff(t) > 0).all() and np.allclose(np.diff(t), 1 / rate, rtol=0, atol=tolerance))
            ):
                return result("invalid_input", "invalid_timebase", n, finite)
        except (TypeError, ValueError):
            return result("invalid_input", "invalid_timebase", n, finite)
    if finite == 0:
        return result("no_signal_information", "no_finite_samples", n, finite)
    if finite != n:
        return result("incomplete_input", "nonfinite_samples", n, finite)
    if np.all(x == x[0]):
        return result("no_signal_information", "constant_no_information", n, finite)
    return result("available", "signal_available", n, finite)


def model_support(validity, fs, samples, minimum_seconds=5):
    if validity.status != "available":
        return "review_required", list(validity.reasons)
    if not 50 <= fs <= 10000:
        return "unsupported", ["unsupported_sampling_rate"]
    if samples / fs < minimum_seconds:
        return "unsupported", ["unsupported_duration"]
    return "available", []
