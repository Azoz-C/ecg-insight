"""Structural sample provenance. No waveform heuristics or quality-model inputs."""

from itertools import pairwise

import numpy as np

from app.models import DataCoverage, DataValidity, EligibleSpan, ValidityInterval

STATES = ("observed", "interpolated", "missing", "invalid", "unknown")
REASONS = {
    "interpolated": "interpolated_data_excluded",
    "missing": "missing_data",
    "invalid": "invalid_input_excluded",
    "unknown": "legacy_validity_unknown",
}


def source_validity(raw, channel="signal", missing=None):
    states = np.where(np.isfinite(raw), "observed", "invalid")
    if missing is not None:
        states[np.asarray(missing, dtype=bool)] = "missing"
    return timeline(states, states, channel)


def timeline(states, source_states, channel, provenance="source"):
    states, source_states = np.asarray(states), np.asarray(source_states)
    changes = np.r_[
        0,
        np.flatnonzero((states[1:] != states[:-1]) | (source_states[1:] != source_states[:-1])) + 1,
        len(states),
    ]
    return DataValidity(
        channel=channel,
        samples=len(states),
        provenance=provenance,
        intervals=[
            ValidityInterval(
                start=int(a), end=int(b), state=str(states[a]), source_state=str(source_states[a])
            )
            for a, b in pairwise(changes)
            if b > a
        ],
    )


def prepared_validity(raw, validity=None, channel="signal"):
    """Record exactly the existing prepare_signal interpolation operation."""
    validity = validity or source_validity(raw, channel)
    if validity.samples != len(raw):
        raise ValueError("Validity sample count differs from the active channel.")
    states = np.empty(len(raw), dtype="U12")
    sources = states.copy()
    for interval in validity.intervals:
        states[interval.start : interval.end] = interval.state
        sources[interval.start : interval.end] = interval.source_state
    # Nonfinite raw samples have just been filled by prepare_signal. Source
    # invalid/missing remains independently auditable. Unknown stays unknown.
    bad = ~np.isfinite(raw) & (states != "unknown")
    sources[bad & (sources == "observed")] = "invalid"
    states[bad] = "interpolated"
    return timeline(states, sources, validity.channel, validity.provenance)


def unknown_validity(samples, channel="unknown"):
    return DataValidity(
        channel=channel,
        samples=samples,
        provenance="legacy_unknown",
        intervals=[ValidityInterval(start=0, end=samples, state="unknown", source_state="unknown")]
        if samples
        else [],
    )


def coverage(validity, fs, lo=0, hi=None, requested_duration=None):
    hi = validity.samples if hi is None else min(hi, validity.samples)
    lo = min(max(0, lo), hi)
    counts = dict.fromkeys(STATES, 0)
    sources = dict.fromkeys(STATES, 0)
    excluded_intervals, last_excluded_end = 0, None
    for interval in validity.intervals:
        a, b = max(lo, interval.start), min(hi, interval.end)
        if a >= b:
            continue
        counts[interval.state] += b - a
        sources[interval.source_state] += b - a
        if interval.state != "observed":
            if last_excluded_end != a:
                excluded_intervals += 1
            last_excluded_end = b
    n, eligible = hi - lo, counts["observed"]
    return DataCoverage(
        channel=validity.channel,
        provenance=validity.provenance,
        start_sample=lo,
        end_sample=hi,
        requested_samples=n,
        requested_duration=n / fs if requested_duration is None else requested_duration,
        sample_duration=n / fs,
        counts=counts,
        durations={k: v / fs for k, v in counts.items()},
        source_counts=sources,
        analysis_eligible_samples=eligible,
        analysis_eligible_duration=eligible / fs,
        analysis_eligible_fraction=eligible / n if n and not counts["unknown"] else None,
        excluded_samples=n - eligible,
        excluded_duration=(n - eligible) / fs,
        excluded_intervals=excluded_intervals,
    )


def eligible_spans(validity, fs):
    spans = []
    for interval in validity.intervals:
        if interval.state != "observed":
            continue
        if spans and spans[-1].end == interval.start:
            spans[-1].end = interval.end
            spans[-1].end_time = interval.end / fs
        else:
            spans.append(
                EligibleSpan(
                    id=f"{validity.channel}:{interval.start}",
                    channel=validity.channel,
                    start=interval.start,
                    end=interval.end,
                    start_time=interval.start / fs,
                    end_time=interval.end / fs,
                )
            )
    return spans


def coverage_reasons(value):
    # Include both source absence and its subsequent interpolation provenance.
    return [reason for state, reason in REASONS.items() if value.counts[state] or value.source_counts[state]]
