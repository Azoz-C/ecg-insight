"""A real-input-only wrapper around the frozen Phase 6C-R QRS experiment.

Version 2 addresses an input-contract defect in version 1. It is not part of
the reported v1 development comparison and changes no boundary parameters.
"""

from __future__ import annotations

import numpy as np

from research.priority6cr.qrs import refine_qrs as refine_qrs_v1


def refine_qrs(signal, fs, r, onset, offset, *, span, observed, neighboring_rs=()):
    """Run v1 only if the original-grid waveform is an explicitly real array."""
    waveform = np.asarray(signal)
    if waveform.ndim != 1 or waveform.dtype.kind not in "iuf":
        raise ValueError("real_numeric_signal_required")
    return refine_qrs_v1(
        waveform,
        fs,
        r,
        onset,
        offset,
        span=span,
        observed=observed,
        neighboring_rs=neighboring_rs,
    )
