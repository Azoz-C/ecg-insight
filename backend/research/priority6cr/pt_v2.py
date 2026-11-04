"""Research-only revision of the P/T extremum proposal's competition check.

This revision checks *all* local extrema before the v1 distance-based filter
can remove a nearby contender. It otherwise preserves the v1 guarded output.
The additional rejection criterion is an engineering hypothesis: closely
spaced extrema may also reflect harmless ripple or physiological morphology.
No scientific accuracy improvement has been established.
"""
from __future__ import annotations

from copy import deepcopy

import numpy as np
from scipy.signal import find_peaks

from research.priority6c.guards import _sample
from research.priority6cr.pt import COMPETITION_RATIO, MIN_PEAK_SEPARATION_S, refine_pt

CANDIDATE_ID = "pt_detrended_extremum_close_competition_v2"


def _has_close_competition(signal, start, end, fs):
    """Check raw local extrema before any distance suppression is applied."""
    segment = signal[start:end + 1]
    if len(segment) < 5 or not np.isfinite(segment).all():
        return False
    magnitude = np.abs(segment - np.linspace(segment[0], segment[-1], len(segment)))
    locations, _ = find_peaks(magnitude)
    if len(locations) < 2:
        return False
    ranked = sorted(locations.tolist(), key=lambda item: (-float(magnitude[item]), item))
    strongest = ranked[0]
    separation = max(1, round(MIN_PEAK_SEPARATION_S * fs))
    return any(
        abs(position - strongest) < separation
        and magnitude[position] >= COMPETITION_RATIO * magnitude[strongest]
        for position in ranked[1:]
    )


def refine_pt_v2(baseline, *, qualified_peaks, qualified_spans, observed, signal):
    """Retain guarded baseline if a close strong competing extremum was hidden.

    This is an isolated revision, not a change to the frozen v1 implementation.
    Baseline, masks and signal are not mutated. The v1 audit proposal is retained
    in the audit entry, but a revoked relocation is no longer reported as one.
    Output remains limited to the same-lead, source-observed guarded waves; no
    independent physiological wave association or accuracy is established.
    """
    out = refine_pt(
        baseline, qualified_peaks=qualified_peaks, qualified_spans=qualified_spans,
        observed=observed, signal=signal,
    )
    out["candidate_id"] = CANDIDATE_ID
    samples = np.asarray(signal)
    fs = float(out["sampling_rate"])
    originals = {beat["sample_index"]: beat for beat in baseline["beats"]}
    guarded = {beat["sample_index"]: beat for beat in out["beats"]}
    for entry in out["audit"]:
        if entry.get("field") not in ("p_peak", "t_peak") or entry.get("decision") not in (
            "relocated", "unchanged",
        ):
            continue
        r = entry["sample_index"]
        name = entry["field"]
        wave = name[0]
        points = guarded[r]["landmarks"]
        onset = _sample(points.get(f"{wave}_onset"))
        offset = _sample(points.get(f"{wave}_offset"))
        if onset is None or offset is None or not _has_close_competition(samples, onset, offset, fs):
            continue
        points[name] = deepcopy(originals[r]["landmarks"][name])
        entry.update(decision="baseline_retained", reason="close_competing_extrema",
                     v1_proposed_sample=entry.get("proposed_sample"))
        entry.pop("shift_samples", None)
        entry.pop("shift_ms", None)
    return out
