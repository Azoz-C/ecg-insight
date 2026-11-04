"""Conservative, source-coordinate LUDB reference utilities.

This module does not score a delineator or access data on import.  A wave's
temporal adjacency to a QRS is not proof of a same-cycle association.
"""

import math
from collections import Counter
from itertools import pairwise

import numpy as np
import wfdb

from app.processing.validity import source_validity
from research.priority6b.acquisition import development_record_path

LEADS = ("i", "ii", "iii", "avr", "avl", "avf", "v1", "v2", "v3", "v4", "v5", "v6")
WAVE_SYMBOLS = {"p": "p", "N": "qrs", "t": "t"}


def raw_annotations(annotation):
    """Copy all source fields and the index in the original WFDB stream."""
    n = len(annotation.sample)
    if any(len(getattr(annotation, name)) != n for name in ("symbol", "subtype", "chan", "num", "aux_note")):
        raise ValueError("inconsistent_annotation_field_lengths")
    return [
        {
            "source_index": i,
            "sample": int(annotation.sample[i]),
            "symbol": str(annotation.symbol[i]),
            "subtype": int(annotation.subtype[i]),
            "chan": int(annotation.chan[i]),
            "num": int(annotation.num[i]),
            "aux_note": str(annotation.aux_note[i]),
        }
        for i in range(n)
    ]


def parse_waves(raw, sample_count):
    """Parse explicit ( peak ) triples, preserving or quarantining every marker.

    Offsets are dataset samples, never shifted to create an interval. Unsupported
    and conflicting markers are returned verbatim with a machine-readable reason.
    """
    if sample_count <= 0:
        raise ValueError("invalid_sample_count")
    indices = [r["source_index"] for r in raw]
    if indices != list(range(len(raw))):
        raise ValueError("source_indices_not_sequential")
    counts = Counter(r["sample"] for r in raw)
    waves, rejected = [], []

    def reject(segment, reason):
        rejected.append({"reason": reason, "annotations": segment})

    i = 0
    while i < len(raw):
        if raw[i]["symbol"] != "(":
            reject([raw[i]], "orphan_or_unsupported_symbol")
            i += 1
            continue
        end = i + 1
        while end < len(raw) and raw[end]["symbol"] not in ("(", ")"):
            end += 1
        if end >= len(raw) or raw[end]["symbol"] == "(":
            reject(raw[i:end], "unterminated_or_nested_group")
            i = end
            continue
        segment = raw[i : end + 1]
        i = end + 1
        if len(segment) != 3 or segment[1]["symbol"] not in WAVE_SYMBOLS:
            reject(segment, "unsupported_group_structure_or_peak")
            continue
        points = [a["sample"] for a in segment]
        if any(not 0 <= x < sample_count for x in points):
            reject(segment, "sample_out_of_bounds")
        elif not points[0] < points[1] < points[2]:
            reject(segment, "invalid_wave_order")
        elif any(counts[x] > 1 for x in points):
            reject(segment, "duplicate_sample_conflict")
        else:
            waves.append(
                {
                    "kind": WAVE_SYMBOLS[segment[1]["symbol"]],
                    "onset": points[0],
                    "peak": points[1],
                    "offset": points[2],
                    "source_indices": [a["source_index"] for a in segment],
                }
            )
    # A backward or overlapping wave sequence must not be used to build beats.
    if any(a["offset"] >= b["onset"] for a, b in pairwise(waves)):
        for wave in waves:
            reject([raw[k] for k in wave["source_indices"]], "overlapping_or_unsorted_waves")
        waves = []
    return {"raw": raw, "waves": waves, "rejected": rejected}


def source_sample(local_sample, crop_start, total_samples):
    if not isinstance(local_sample, int) or not isinstance(crop_start, int):
        raise TypeError("integer_indices_required")
    value = local_sample + crop_start
    if local_sample < 0 or crop_start < 0 or not 0 <= value < total_samples:
        raise ValueError("sample_out_of_bounds")
    return value


def sample_time(sample, fs, total_samples):
    if not isinstance(sample, int) or not 0 <= sample < total_samples or not math.isfinite(fs) or fs <= 0:
        raise ValueError("invalid_coordinate")
    return sample / fs


def load_development_record(staged_root, record, lead):
    """Load a permitted development record on its original physical sample grid.

    The allow-list guards accidental access; OS/user isolation must be managed
    separately. This function is not an access-control boundary against its user.
    """
    path = str(development_record_path(staged_root, str(record)))
    lead = str(lead).lower()
    if lead not in LEADS:
        raise ValueError("unresolved_lead")
    header = wfdb.rdheader(path)
    names = [str(x).lower() for x in header.sig_name]
    if len(names) != len(set(names)) or names.count(lead) != 1:
        raise ValueError("ambiguous_header_lead_mapping")
    index = names.index(lead)
    if header.units[index] not in ("mV", "uV", "V") or not header.adc_gain[index]:
        raise ValueError("unsupported_units_or_gain")
    record_data = wfdb.rdrecord(path, channels=[index], physical=True)
    signal = np.asarray(record_data.p_signal[:, 0], dtype=float)
    if len(signal) != header.sig_len or not math.isfinite(header.fs) or header.fs <= 0:
        raise ValueError("invalid_signal_length_or_rate")
    units_to_mv = {"mV": 1.0, "uV": 0.001, "V": 1000.0}
    signal_mv = signal * units_to_mv[header.units[index]]
    ann = wfdb.rdann(path, lead)
    raw = raw_annotations(ann)
    return {
        "record": str(record),
        "lead": lead,
        "fs": float(header.fs),
        "sample_count": int(header.sig_len),
        "header_lead_index": index,
        "source_units": header.units[index],
        "gain": float(header.adc_gain[index]),
        "baseline": int(header.baseline[index]),
        "signal_mv": signal_mv,
        "validity": source_validity(signal_mv, channel=lead),
        "annotations": parse_waves(raw, int(header.sig_len)),
    }


def reference_beats(waves, observed, fs):
    """Construct QRS-only beats; P/T links are deliberately not inferred."""
    observed = _observed_mask(observed)
    beats = []
    for wave in waves:
        if wave["kind"] != "qrs":
            continue
        a, b = wave["onset"], wave["offset"]
        complete_support = 0 <= a < b < len(observed) and all(observed[a : b + 1])
        beats.append(
            {
                "qrs": wave,
                "p": None,
                "t": None,
                "p_reason": "same_beat_association_unverified",
                "t_reason": "same_beat_association_unverified",
                "qrs_duration_ms": (b - a) / fs * 1000
                if complete_support and math.isfinite(fs) and fs > 0
                else None,
                "qrs_reason": None
                if complete_support and math.isfinite(fs) and fs > 0
                else "invalid_or_excluded_support",
            }
        )
    return beats


def reference_interval(start, end, observed, fs):
    """Low-level arithmetic only; caller must already verify same beat and lead.

    This helper does not establish association. Use reference_measurements for
    the supported public beat-level result.
    """
    observed = _observed_mask(observed)
    if start is None or end is None:
        return {"value_ms": None, "reason": "missing_or_unverified_endpoint"}
    if (
        not isinstance(start, int)
        or not isinstance(end, int)
        or not math.isfinite(fs)
        or fs <= 0
        or not 0 <= start < end < len(observed)
    ):
        return {"value_ms": None, "reason": "invalid_order_or_bounds"}
    if not all(observed[start : end + 1]):
        return {"value_ms": None, "reason": "invalid_or_excluded_support"}
    return {"value_ms": (end - start) / fs * 1000, "reason": None}


def _observed_mask(observed):
    mask = np.asarray(observed)
    if mask.ndim != 1 or mask.dtype != np.dtype(bool):
        raise ValueError("explicit_boolean_observed_mask_required")
    return mask


def reference_measurements(beat, observed, fs):
    """Beat-level references; do not attach P/T without qualified association."""
    qrs = beat["qrs"]
    return {
        "pr_ms": {"value_ms": None, "reason": "same_beat_association_unverified"},
        "qrs_duration_ms": reference_interval(qrs["onset"], qrs["offset"], observed, fs),
        "qt_ms": {"value_ms": None, "reason": "same_beat_association_unverified"},
        "p_duration_ms": {"value_ms": None, "reason": "same_beat_association_unverified"},
    }


def match_qrs_to_r(intervals, peaks):
    """Degree-one edges only; inputs must be same record, lead and source grid."""
    if any(a < 0 or b <= a for a, b in intervals) or any(not isinstance(x, int) or x < 0 for x in peaks):
        raise ValueError("invalid_matching_input")
    ref_edges = [[j for j, r in enumerate(peaks) if a <= r <= b] for a, b in intervals]
    det_edges = [[i for i, (a, b) in enumerate(intervals) if a <= r <= b] for r in peaks]
    pairs = [(i, row[0]) for i, row in enumerate(ref_edges) if len(row) == 1 and len(det_edges[row[0]]) == 1]
    used_ref = {a for a, _ in pairs}
    used_det = {b for _, b in pairs}
    return {
        "pairs": pairs,
        "reference_edges": ref_edges,
        "detection_edges": det_edges,
        "unmatched_reference": [i for i in range(len(intervals)) if i not in used_ref],
        "unmatched_detection": [i for i in range(len(peaks)) if i not in used_det],
        "ambiguous_reference": [i for i, e in enumerate(ref_edges) if e and i not in used_ref],
        "ambiguous_detection": [i for i, e in enumerate(det_edges) if e and i not in used_det],
    }
