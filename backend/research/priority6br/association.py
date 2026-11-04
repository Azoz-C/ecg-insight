"""Conservative structural review of LUDB wave candidates, without scoring.

Temporal proximity cannot establish physiological cardiac-cycle identity.
Therefore this module never promotes a P or T candidate to an associated
reference and never returns PR, QT or P-wave-duration values.  Source and
expert-annotation semantics must first be independently qualified.
"""

from __future__ import annotations

import math
from collections import Counter
from itertools import pairwise


def _wave_support(observed, start, end):
    return all(observed[start : end + 1])


def review_candidates(waves, *, record, lead, fs, observed, upstream_rejections):
    """Review contextual candidates from a single record/lead/source grid.

    ``waves`` must already be parsed and carry the same nonempty record and
    lead identifiers on every item plus a unique source-index tuple. The
    returned candidates are explicitly unverified, not measurements. Unknown,
    missing, invalid, and interpolated samples must all be False in observed.
    Any upstream rejected markers make P/T context unsupported for the stream.
    """
    if type(upstream_rejections) is not bool:
        raise ValueError("explicit_upstream_rejections_flag_required")
    if not isinstance(record, str) or not record or not isinstance(lead, str) or not lead:
        raise ValueError("record_and_lead_required")
    if isinstance(fs, bool) or not isinstance(fs, (int, float)) or not math.isfinite(fs) or fs <= 0:
        raise ValueError("invalid_sampling_rate")
    if not observed or any(type(value) is not bool for value in observed):
        raise ValueError("explicit_boolean_observed_mask_required")
    n = len(observed)
    seen = set()
    ordered = []
    for original in waves:
        wave = dict(original)
        if wave.get("record") != record or wave.get("lead") != lead:
            raise ValueError("record_or_lead_mismatch")
        kind = wave.get("kind")
        points = tuple(wave.get(key) for key in ("onset", "peak", "offset"))
        ids = wave.get("source_indices")
        if (
            kind not in {"p", "qrs", "t"}
            or any(type(x) is not int for x in points)
            or not 0 <= points[0] < points[1] < points[2] < n
            or not isinstance(ids, (list, tuple))
            or len(ids) != 3
            or any(type(x) is not int or x < 0 for x in ids)
            or len(set(ids)) != 3
            or not ids[0] < ids[1] < ids[2]
            or seen.intersection(ids)
        ):
            raise ValueError("unsupported_or_conflicting_wave")
        seen.update(ids)
        wave["source_indices"] = list(ids)
        ordered.append(wave)
    if any(
        a["offset"] >= b["onset"] or a["source_indices"][-1] >= b["source_indices"][0]
        for a, b in pairwise(ordered)
    ):
        raise ValueError("unsupported_overlapping_wave_groups")

    qrs = [wave for wave in ordered if wave["kind"] == "qrs"]
    other = [wave for wave in ordered if wave["kind"] in {"p", "t"}]
    used_candidates = set()
    result = []
    for index, beat in enumerate(qrs):
        qstart, qend = beat["onset"], beat["offset"]
        qvalid = _wave_support(observed, qstart, qend)
        duration = (qend - qstart) / fs * 1000 if qvalid else None
        if not qvalid:
            qrs_status = "invalid_signal_support"
        elif not math.isfinite(duration) or duration <= 0:
            qrs_status = "invalid_numeric_result"
            duration = None
        else:
            qrs_status = "qualified_structure_only"
        entry = {
            "record": record,
            "lead": lead,
            "qrs": beat,
            "qrs_duration_ms": duration,
            "qrs_status": qrs_status,
            "pr_ms": None,
            "qt_ms": None,
            "p_duration_ms": None,
        }
        for kind in ("p", "t"):
            if upstream_rejections:
                entry[kind] = {"status": "unsupported_pattern", "candidate_sources": []}
                continue
            neighbor = index - 1 if kind == "p" else index + 1
            if neighbor < 0 or neighbor >= len(qrs):
                entry[kind] = {"status": "unsupported_pattern", "candidate_sources": []}
                continue
            left = qrs[neighbor]["offset"] if kind == "p" else qend
            right = qstart if kind == "p" else qrs[neighbor]["onset"]
            choices = [
                wave for wave in other
                if wave["kind"] == kind and left < wave["onset"] and wave["offset"] < right
            ]
            source_ids = [wave["source_indices"] for wave in choices]
            used_candidates.update(tuple(ids) for ids in source_ids)
            if not qvalid or not _wave_support(observed, left, right):
                status = "invalid_signal_support"
            elif not choices:
                status = "missing_reference"
            elif len(choices) > 1:
                status = "ambiguous_association"
            else:
                status = "same_beat_association_unverified"
            entry[kind] = {"status": status, "candidate_sources": source_ids}
        result.append(entry)
    unmatched = [wave for wave in other if tuple(wave["source_indices"]) not in used_candidates]
    # No candidates are associated, including those in an ambiguous interval.
    return {"beats": result, "unassociated_waves": other, "outside_context_waves": unmatched}


def count_states(review):
    """Non-patient-level summary suitable for bounded qualification."""
    counts = Counter()
    for beat in review["beats"]:
        counts["qrs_beats"] += 1
        counts["qrs_" + beat["qrs_status"]] += 1
        for kind in ("p", "t"):
            counts[kind + "_" + beat[kind]["status"]] += 1
    counts["unassociated_waves"] += len(review["unassociated_waves"])
    counts["outside_context_waves"] += len(review["outside_context_waves"])
    return dict(counts)
