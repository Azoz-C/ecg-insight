"""Deterministic research scoring and synthetic provenance, independent of detector outcomes."""

import re
from functools import lru_cache

import numpy as np

from app.models import Analysis, DataValidity, ProcessingConfig, Quality, Summary, ValidityInterval
from app.processing.beats import segment_beats
from app.processing.features import rhythm_metrics
from app.processing.filters import filter_signal
from app.processing.peaks import detect_r_peaks
from app.processing.preprocessing import prepare_signal
from app.processing.qualified import qualify_analysis
from app.processing.validity import prepared_validity

BEAT_SYMBOLS = frozenset("NLRBAaJSVrFejnE/fQ?")
TOLERANCE_SECONDS = 0.150
DISTANCE_BINS = [0, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, float("inf")]


def flutter_intervals(samples, symbols, n):
    """Closed marker interval represented as half-open samples [start, end+1)."""
    intervals, start = [], None
    for sample, symbol in zip(samples, symbols, strict=True):
        if symbol == "[":
            if start is not None:
                raise ValueError("Nested flutter interval")
            start = int(sample)
        elif symbol == "]":
            if start is None:
                raise ValueError("Unpaired flutter end")
            intervals.append((start, min(n, int(sample) + 1)))
            start = None
        elif symbol == "!" and start is None:
            raise ValueError("Flutter marker outside a bracketed interval")
    if start is not None:
        intervals.append((start, n))
    return intervals


def inside(samples, intervals):
    samples = np.asarray(samples)
    mask = np.zeros(len(samples), dtype=bool)
    for start, end in intervals:
        mask |= (samples >= start) & (samples < end)
    return mask


def references(annotation, n):
    vf = flutter_intervals(annotation.sample, annotation.symbol, n)
    is_beat = np.array([s in BEAT_SYMBOLS for s in annotation.symbol])
    return annotation.sample[is_beat], np.array(annotation.symbol)[is_beat], vf


def match_beats(reference, detection, fs):
    """Ordered maximum-cardinality assignment, then minimum total absolute offset.

    Independent temporal compatibility components keep the dynamic program small.
    Equal objectives resolve by lexicographically earliest (reference, detection)
    index pairs. Duplicate detections remain distinct candidates, never extra TP.
    This is our specified matcher, not a claim of equivalence to WFDB bxb.
    """
    ref, det = np.asarray(reference, dtype=int), np.asarray(detection, dtype=int)
    if fs <= 0 or np.any(np.diff(ref) < 0) or np.any(np.diff(det) < 0):
        raise ValueError("Positive fs and ordered sample coordinates are required")
    tolerance = TOLERANCE_SECONDS * fs
    parent = list(range(len(ref) + len(det)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    edges = []
    for i, sample in enumerate(ref):
        lo = np.searchsorted(det, sample - tolerance, side="left")
        hi = int(np.searchsorted(det, sample + tolerance, side="right"))
        for j in range(int(lo), hi):
            parent[root(len(ref) + j)] = root(i)
            edges.append((i, j))
    components = {}
    for i, j in edges:
        a, b = components.setdefault(root(i), (set(), set()))
        a.add(i)
        b.add(j)
    pairs = []
    for rs, ds in components.values():
        ri, di = sorted(rs), sorted(ds)

        def key(p):
            return (-len(p), sum(abs(int(ref[i]) - int(det[j])) for i, j in p), p)

        @lru_cache(None)
        def solve(a, b, ri=tuple(ri), di=tuple(di)):
            if a == len(ri) or b == len(di):
                return ()
            options = [solve(a + 1, b), solve(a, b + 1)]
            if abs(int(ref[ri[a]]) - int(det[di[b]])) <= tolerance:
                options.append(((ri[a], di[b]),) + solve(a + 1, b + 1))
            return min(options, key=key)

        pairs.extend(solve(0, 0))
    pairs.sort()
    offsets = {i: int(det[j]) - int(ref[i]) for i, j in pairs}
    used = {j for _, j in pairs}
    return offsets, [j for j in range(len(det)) if j not in used]


def metrics(tp, fp, fn, offsets=(), fs=360):
    result = {"tp": int(tp), "fp": int(fp), "fn": int(fn)}
    for name, numerator, denominator in (
        ("sensitivity", tp, tp + fn),
        ("ppv", tp, tp + fp),
        ("f1", 2 * tp, 2 * tp + fp + fn),
    ):
        result[name] = numerator / denominator if denominator else None
        result[name + "_unavailable_reason"] = None if denominator else "zero_denominator"
    values = np.asarray(list(offsets), dtype=float) * 1000 / fs
    for name, x in (("signed", values), ("absolute", np.abs(values))):
        for q in (0, 5, 50, 95, 99, 100):
            result[f"{name}_offset_ms_p{q}"] = float(np.percentile(x, q)) if len(x) else None
    result["timing_unavailable_reason"] = (
        None if len(values) else "timing_offsets_not_supplied" if tp else "no_matched_beats"
    )
    return result


def score(reference, detection, fs, spans, excluded=()):
    """Match separately within each available span, never across a gap/VF interval.

    Caller spans partition observed processable regions. Exclusions split them
    again; predictions in exclusions are activity, never ordinary false positives.
    """
    ref, det = np.asarray(reference), np.asarray(detection)
    match, fp, eligible = {}, [], set()
    for start, end in spans:
        pieces = [(start, end)]
        for a, b in excluded:
            pieces = [(x, y) for lo, hi in pieces for x, y in ((lo, min(hi, a)), (max(lo, b), hi)) if y > x]
        for a, b in pieces:
            ri = np.flatnonzero((ref >= a) & (ref < b))
            di = np.flatnonzero((det >= a) & (det < b))
            local, extra = match_beats(ref[ri], det[di], fs)
            match.update({int(ri[i]): offset for i, offset in local.items()})
            fp.extend(int(di[i]) for i in extra)
            eligible.update(map(int, ri))
    return metrics(len(match), len(fp), len(eligible) - len(match), match.values(), fs), match, fp, eligible


def nstdb_identity(record):
    parsed = re.fullmatch(r"(118|119)e(24|18|12|06|00|_6)", record)
    if not parsed:
        raise ValueError("Not an official NSTDB ECG derivative")
    return parsed[1], -6 if parsed[2] == "_6" else int(parsed[2])


def noise_schedule(n, fs):
    result = [{"start": 0, "end": min(n, round(300 * fs)), "condition": "initial_clean"}]
    start, noisy = round(300 * fs), True
    while start < n:
        end = min(n, start + round(120 * fs))
        result.append({"start": start, "end": end, "condition": "noisy" if noisy else "interleaved_clean"})
        start, noisy = end, not noisy
    return result


def core(raw, fs, config=None):
    """Actual production scientific functions; no SQI/model calls or quality gating."""
    prepared, warnings = prepare_signal(raw, fs)
    stages, coefficients = filter_signal(prepared, fs, config or ProcessingConfig())
    peaks, detector = detect_r_peaks(stages["filtered"], fs)
    return stages, peaks, {"warnings": warnings, "coefficients": coefficients, "detector": detector}


def gap_bounds(anchor, length, distance, side):
    if side == "before":
        end = anchor - distance
        return end - length, end
    if side == "after":
        start = anchor + distance + 1
        return start, start + length
    if side == "inside":
        return anchor - length // 2, anchor - length // 2 + length
    raise ValueError(side)


def perturb(raw, fs, gaps, state="interpolated", source="invalid", reachable=True, channel="0"):
    """Synthetic evidence is explicitly marked in the external experiment manifest.

    Only accepted nonfinite cases go through prepare_signal/prepared_validity.
    missing/invalid replay states and large gaps are research-only timelines.
    """
    result = np.asarray(raw).copy()
    intervals, cursor = [], 0
    for start, end in sorted(gaps):
        if not 0 <= cursor <= start < end <= len(raw):
            raise ValueError("Invalid or overlapping gap")
        if start > cursor:
            intervals.append(
                ValidityInterval(start=cursor, end=start, state="observed", source_state="observed")
            )
        intervals.append(ValidityInterval(start=start, end=end, state=state, source_state=source))
        result[start:end] = np.nan
        cursor = end
    if cursor < len(raw):
        intervals.append(
            ValidityInterval(start=cursor, end=len(raw), state="observed", source_state="observed")
        )
    validity = DataValidity(channel=str(channel), samples=len(raw), intervals=intervals)
    if reachable:
        if state != "interpolated" or source not in {"invalid", "missing"}:
            raise ValueError("Accepted nonfinite imports become interpolated")
        prepare_signal(result, fs)  # Enforce the unchanged importer rules.
        validity = prepared_validity(result, validity)
    return result, validity


def qualified(raw, fs, validity):
    """Call the actual Priority #1 path; empty quality evidence cannot gate a sample.

    No all-observed shortcut here: at least one exclusion is required. Thus the
    Analysis shell's original beats/morphology are never used by qualify_analysis.
    """
    if all(i.state == "observed" for i in validity.intervals):
        raise ValueError("Use core for all-observed baseline")
    analysis = Analysis(
        summary=Summary(
            duration=(len(raw) - 1) / fs,
            sampling_rate=fs,
            samples=len(raw),
            beats=None,
            mean_hr=None,
            min_hr=None,
            max_hr=None,
            mean_rr=None,
            quality_score=None,
            quality_label="Research adapter: quality not evaluated",
            flags=None,
        ),
        rhythm=rhythm_metrics(np.array([])),
        quality=Quality(),
        beats=[],
        events=[],
        morphology={},
        processing_config=ProcessingConfig(),
        revision="priority2-research",
        warnings=[],
        debug={},
        data_validity=validity,
    )
    arrays = {"raw": raw}
    result = qualify_analysis(analysis, arrays)
    return result, arrays["qualified_filtered"]


def full_analysis_adapter(raw, fs):
    """Used in tests to compare the adapter's detector and segmentation with analyze."""
    stages, peaks, _ = core(raw, fs)
    beats, _, _, _ = segment_beats(stages["filtered"], peaks, fs)
    return stages, beats


def robust_scale(raw):
    value = float(np.quantile(raw, 0.75) - np.quantile(raw, 0.25))
    return value if np.isfinite(value) and value > 0 else None


def boundary_distance(samples, gaps):
    """Distance to first/last observed sample adjoining a new gap (zero at edge)."""
    edges = [x for a, b in gaps for x in (a - 1, b)]
    return np.min(np.abs(np.asarray(samples)[:, None] - np.asarray(edges)[None, :]), axis=1)
