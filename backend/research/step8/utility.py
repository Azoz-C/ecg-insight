"""Additional detector utility summaries; originals and excluded gaps retained."""

from itertools import pairwise

import numpy as np

from research.step8.contracts import require


def matched_pairs(reference, detected, tolerance=0.15):
    a, b = np.asarray(reference, float), np.asarray(detected, float)
    require(
        np.isfinite(a).all() and np.isfinite(b).all() and (np.diff(a) > 0).all() and (np.diff(b) > 0).all(),
        "invalid_beat_timebase",
    )
    pairs, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        rounding = 8 * np.finfo(float).eps * max(1, abs(a[i]), abs(b[j]))
        if abs(a[i] - b[j]) <= tolerance + rounding:
            pairs.append((i, j))
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return pairs


def restricted_rr(beats, accepted_intervals):
    """Only original adjacent beats wholly within one accepted contiguous interval."""
    beats = np.asarray(beats, float)
    require(np.isfinite(beats).all() and (np.diff(beats) > 0).all(), "invalid_beat_timebase")
    intervals = sorted(accepted_intervals)
    for a, b in intervals:
        require(np.isfinite([a, b]).all() and 0 <= a < b, "invalid_accepted_interval")
    require(
        all(intervals[i][1] <= intervals[i + 1][0] for i in range(len(intervals) - 1)),
        "overlapping_accepted_intervals",
    )
    # Merge touching intervals only; any excluded positive-length gap remains a boundary.
    merged = []
    for a, b in intervals:
        if merged and merged[-1][1] == a:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [
        float((right - left) * 1000)
        for left, right in pairwise(beats)
        if any(a <= left < right < b for a, b in merged)
    ]


def detector_metrics(reference, detected, accepted_intervals=None):
    a, b = np.asarray(reference, float), np.asarray(detected, float)
    pairs = matched_pairs(a, b)
    eligible = lambda t: (
        accepted_intervals is None or any(start <= t < end for start, end in accepted_intervals)
    )
    selected = [(i, j) for i, j in pairs if eligible(a[i]) and eligible(b[j])]
    nr, nd = sum(eligible(t) for t in a), sum(eligible(t) for t in b)
    tp = len(selected)
    sensitivity, ppv = tp / nr if nr else None, tp / nd if nd else None
    timing = [abs(a[i] - b[j]) * 1000 for i, j in selected]
    hr_errors = []
    for (i, j), (k, l) in pairwise(selected):
        if (
            k == i + 1
            and l == j + 1
            and (
                accepted_intervals is None
                or any(
                    start <= min(a[i], b[j]) and max(a[k], b[l]) < end for start, end in accepted_intervals
                )
            )
        ):
            hr_errors.append(abs(60 / (a[k] - a[i]) - 60 / (b[l] - b[j])))
    return {
        "reference_beats": nr,
        "detected_beats": nd,
        "matched": tp,
        "sensitivity": sensitivity,
        "positive_predictive_value": ppv,
        "f1": 2 * tp / (nr + nd) if nr + nd else None,
        "timing_mae_ms": float(np.mean(timing)) if timing else None,
        "heart_rate_mae_bpm": float(np.mean(hr_errors)) if hr_errors else None,
        "heart_rate_pair_support": len(hr_errors),
    }


def measurement_report(reference, detected, duration, accepted_intervals, readable_intervals):
    restricted_rr(detected, accepted_intervals)  # Validate routing boundaries before reporting.
    require(
        duration > 0 and all(b <= duration for a, b in accepted_intervals), "invalid_duration_or_coverage"
    )
    readable_duration = sum(b - a for a, b in readable_intervals)
    retained = sum(
        max(0, min(b, d) - max(a, c)) for a, b in accepted_intervals for c, d in readable_intervals
    )
    return {
        "original": detector_metrics(reference, detected),
        "quality_restricted_additional": detector_metrics(reference, detected, accepted_intervals),
        "restricted_rr_ms": restricted_rr(detected, accepted_intervals),
        "coverage": sum(b - a for a, b in accepted_intervals) / duration,
        "readable_retention": retained / readable_duration if readable_duration else None,
        "status": "descriptive_comparison_requires_patient_and_rhythm_stratified_review",
    }


def cached_measurement_report(path):
    """Extend historical Step 2 outputs without rerunning or modifying them."""
    import json

    from research.step8.contracts import ROOT, read_json, write_new

    audit = read_json(ROOT / "backend/research/reports/step2-noise-stress-dataset-audit.json")
    metadata = {r["segment_id"]: r for r in audit["segments"]}
    rows = []
    source = ROOT / "backend/research/reports/step2-noise-stress-predictions.jsonl"
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            cached = json.loads(line)
            meta = metadata[cached["segment_id"]]
            fs = meta["sampling_rate"]
            ref = np.array(cached["rpeak"]["reference_scored"], float) / fs
            det = np.array(cached["rpeak"]["detected_scored"], float) / fs
            accepted = [
                (w["start"], w["end"])
                for w in cached["qdb_native_windows"]
                if w["combined_review_status"] == "no_additional_warning"
            ]
            report = measurement_report(ref, det, 30, accepted, [])
            require(
                abs(report["original"]["f1"] - cached["rpeak"]["f1"]) < 1e-12,
                "historical_beat_matching_discrepancy",
            )
            rows.append(
                {
                    "segment_id": cached["segment_id"],
                    "patient": cached["subject_id"],
                    "condition": cached["noise_type"],
                    "snr_db": cached["snr_db"],
                    **report,
                }
            )
    result = {
        "status": "historical_descriptive_extension_only",
        "rows": rows,
        "limitations": [
            "Uses original cached detections and original research warning policy; no new candidate tested.",
            "Readable retention remains null without independent interval quality annotations.",
            "Matching retains the historical 0.25 s edge exclusion and 0.15 s tolerance.",
            "Rhythm-specific human review and independent patient utility evaluation remain required.",
        ],
    }
    write_new(path, result)
    return result
