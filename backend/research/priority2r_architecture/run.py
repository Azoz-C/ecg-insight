"""Faithful native architecture comparisons on frozen exposed development inputs."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import time
from bisect import bisect_left
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from pathlib import Path

import numpy as np

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2.evaluation import core, inside, metrics, score
from research.priority2r.data import read_known_record
from research.priority2r_architecture.detectors import (
    DecisionEventAggregator,
    Detection,
    details,
    detect_with_units,
    localize_extrema,
    trace_json,
)
from research.priority2r_phase3.common import ROOT, digest, read, save

DOCS = ROOT / "docs/priority2r/architecture-cycle"
OUT = ROOT / "backend/research/results/priority2r/architecture-cycle"
P2 = ROOT / "docs/priority2"
C2 = ROOT / "docs/priority2r/cycle2"
ARCHES = ("frozen_current", "wfdb_xqrs_4_3_1_default", "wfdb_gqrs_4_3_1_default")
ALT = ARCHES[1:]
FS_TOLERANCE = 0.150
GQRS_TIMEOUT_BASE_SECONDS = 720.0
GQRS_TIMEOUT_REFERENCE_SAMPLES = 650000
GQRS_TIMEOUT_MIN_SECONDS = 30.0
_GQRS_WORKER_POOL = None


def csv_write(path, rows, fields=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite architecture evidence: {path}")
    if fields is None:
        fields = list(dict.fromkeys(key for row in rows for key in row))
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "xt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def csv_read(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe(v) for v in value]
    if isinstance(value, np.ndarray):
        return safe(value.tolist())
    if isinstance(value, np.generic):
        return safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def integer_sample(value):
    """Parse whole-sample coordinates serialized by JSON/CSV without truncation."""
    numeric = float(value)
    if not math.isfinite(numeric) or not numeric.is_integer():
        raise ValueError(f"Expected an integral sample coordinate, got {value!r}")
    return int(numeric)


def _full_match_changes(full_status, full_matches, segment_matches, eligible):
    """Compare against a full-record run only when that run produced valid output."""
    if full_status not in {"success", "success_zero_detections"}:
        return None, None
    eligible = set(eligible)
    full_matches = set(full_matches) & eligible
    segment_matches = set(segment_matches) & eligible
    return len(full_matches - segment_matches), len(segment_matches - full_matches)


def _full_detection_from_canonical_row(full_row, cached_result=None):
    """Keep the sealed full-stage status authoritative over potentially stale caches."""
    status = full_row["detector_status"]
    if status in {"success", "success_zero_detections"}:
        if cached_result is None:
            raise ValueError("A successful full-record row requires its cached detections")
        return cached_result
    return Detection(
        architecture=full_row["architecture"],
        status=status,
        error_type=full_row.get("error_type") or None,
        error_message=full_row.get("error_message") or None,
        initialization=full_row.get("initialization") or "not_run",
    )


def save_gz_json(path, data, *, replace=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not replace:
        raise FileExistsError(path)
    temporary = path.with_name(path.name + ".tmp")
    with gzip.open(temporary, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(safe(data), stream, indent=2, allow_nan=False)
        stream.write("\n")
    os.replace(temporary, path)


def _trace_marker_path(path):
    path = Path(path)
    return path.with_name(path.name + ".complete.json")


def _write_trace_marker(path):
    path = Path(path)
    marker = _trace_marker_path(path)
    temporary = marker.with_name(marker.name + ".tmp")
    data = {"status": "complete", "file_size": path.stat().st_size, "sha256": digest(path)}
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")
    os.replace(temporary, marker)


class DecisionEventSpool:
    """Aggregate repeated backsearch calls without retaining millions of copies."""

    def __init__(self, trace_path):
        self.trace_path = Path(trace_path)
        self.aggregator = DecisionEventAggregator()

    def __enter__(self):
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        return self

    def __call__(self, event):
        self.aggregator.add(event)

    def __exit__(self, exc_type, exc_value, traceback):
        return None

    def finalize(self, result):
        trace = trace_json(result)
        trace["summary"]["decision_counts"] = {
            "internal_failure_stage_exposed": True,
            **result.final_state.get("decision_counts", {}),
        }
        trace["threshold_decisions"] = self.aggregator.events()
        save_gz_json(self.trace_path, trace, replace=self.trace_path.exists())
        _write_trace_marker(self.trace_path)


def _fresh_detection(architecture, array, fs, *, units, adc_mv_per_count, adc_offset, keep_trace, decision_samples, trace_path):
    if architecture == "wfdb_xqrs_4_3_1_default" and keep_trace:
        with DecisionEventSpool(trace_path) as spool:
            result = detect_with_units(
                architecture, array, fs, units=units,
                adc_mv_per_count=adc_mv_per_count, adc_offset=adc_offset,
                decision_sink=spool,
                capture_decisions=bool(decision_samples),
                decision_samples=decision_samples,
                decision_radius=round(FS_TOLERANCE * fs),
            )
        spool.finalize(result)
        return result
    result = _detect_with_watchdog(
        architecture, array, fs, units=units,
        adc_mv_per_count=adc_mv_per_count, adc_offset=adc_offset,
        capture_decisions=bool(decision_samples),
        decision_samples=decision_samples,
        decision_radius=round(FS_TOLERANCE * fs),
    )
    if architecture == "wfdb_xqrs_4_3_1_default" and decision_samples:
        save_gz_json(trace_path, trace_json(result), replace=trace_path.exists())
        _write_trace_marker(trace_path)
    return result


def _run_detector_worker(architecture, array, fs, kwargs):
    return detect_with_units(architecture, array, fs, **kwargs)


def _stop_gqrs_worker_pool():
    global _GQRS_WORKER_POOL
    if _GQRS_WORKER_POOL is None:
        return
    workers = list((_GQRS_WORKER_POOL._processes or {}).values())
    _GQRS_WORKER_POOL.shutdown(wait=False, cancel_futures=True)
    for worker in workers:
        if worker.is_alive():
            worker.terminate()
        worker.join(timeout=2)
    _GQRS_WORKER_POOL = None


def _detect_with_watchdog(architecture, array, fs, **kwargs):
    global _GQRS_WORKER_POOL
    if architecture != "wfdb_gqrs_4_3_1_default":
        return detect_with_units(architecture, array, fs, **kwargs)
    if _GQRS_WORKER_POOL is None:
        _GQRS_WORKER_POOL = ProcessPoolExecutor(max_workers=1, max_tasks_per_child=32)
    timeout_seconds = max(
        GQRS_TIMEOUT_MIN_SECONDS,
        GQRS_TIMEOUT_BASE_SECONDS * len(array) / GQRS_TIMEOUT_REFERENCE_SAMPLES,
    )
    started = time.perf_counter()
    future = _GQRS_WORKER_POOL.submit(_run_detector_worker, architecture, array, fs, kwargs)
    try:
        return future.result(timeout=timeout_seconds)
    except FutureTimeoutError:
        _stop_gqrs_worker_pool()
        return Detection(
            architecture=architecture,
            status="execution_timeout",
            runtime_seconds=time.perf_counter() - started,
            error_type="DetectorExecutionTimeout",
            error_message=f"WFDB GQRS did not return within the fixed {timeout_seconds:.3f}s research execution budget.",
            initialization="timeout_before_result",
            final_state={"timeout_seconds": timeout_seconds, "timeout_reference_samples": GQRS_TIMEOUT_REFERENCE_SAMPLES},
        )


def save_cache_result(architecture, raw, fs, units, adc_mv_per_count, adc_offset, result):
    key, _ = _cache_key(architecture, raw, fs, units, adc_mv_per_count, adc_offset)
    folder = OUT / "detector-cache" / architecture
    folder.mkdir(parents=True, exist_ok=True)
    data_path, meta_path = folder / f"{key}.npz", folder / f"{key}.json"
    temporary_data = data_path.with_name(data_path.name + ".tmp")
    with temporary_data.open("wb") as stream:
        np.savez_compressed(stream, fiducials=result.fiducials)
    os.replace(temporary_data, data_path)
    meta = details(result)
    meta.pop("decision_counts", None)
    temporary_meta = meta_path.with_name(meta_path.name + ".tmp")
    with temporary_meta.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(safe(meta), stream, indent=2, allow_nan=False)
        stream.write("\n")
    os.replace(temporary_meta, meta_path)


def require_protocol():
    seal = read(DOCS / "architecture-study-seal.json")
    assert seal["status"] == "passed" and seal["sealed_before_scoring"]
    assert digest(DOCS / "architecture-eligibility.json") == seal["eligibility_sha256"]
    assert digest(DOCS / "architecture-study-protocol.json") == seal["protocol_sha256"]
    assert digest(DOCS / "architecture-source-audit.json") == seal["source_audit_sha256"]
    start = read(DOCS / "start/architecture-cycle-start.json")
    assert start["status"] == "passed"
    return read(DOCS / "architecture-study-protocol.json")


def verify_context_design():
    design_path = C2 / "boundary-context-design.json"
    design = read(design_path)
    plan_seal = read(C2 / "cycle2-experiment-seal.json")
    assert design["status"] == "passed"
    assert design["design_plan_sealed_before_outcomes"] is True
    assert design["selection_rows"] == 330
    assert design["pair_count_per_stratum"] == 36
    assert design["total_context_pairs"] == 11880
    assert plan_seal["sealed_before_results"] is True
    assert plan_seal["sha256"] == design["design_plan_sha256"]
    assert digest(C2 / "cycle2-experiment-plan.json") == design["design_plan_sha256"]
    assert digest(C2 / "cycle2-experiment-seal.json") == design["design_plan_seal_sha256"]
    assert digest(C2 / "boundary-context-selection.csv") == design["selection_sha256"]
    assert digest(C2 / "boundary-context-surface.csv") == design["context_surface_sha256"]
    inventory = {row["path"]: row["sha256"] for row in read(C2 / "cycle2-artifact-inventory.json")}
    context_path = C2 / "short-span-context-results.csv"
    relative_path = context_path.relative_to(ROOT).as_posix()
    assert relative_path in inventory
    assert digest(context_path) == inventory[relative_path]
    return design


def _cache_key(architecture, raw, fs, units, adc_mv_per_count, adc_offset):
    array = np.ascontiguousarray(np.asarray(raw, dtype=np.float64))
    digestor = hashlib.sha256()
    digestor.update(architecture.encode())
    digestor.update(repr(float(fs)).encode())
    digestor.update(repr((units, adc_mv_per_count, float(adc_offset))).encode())
    digestor.update(array.tobytes())
    return digestor.hexdigest(), array


def _cached_trace_path(architecture, raw, fs, units):
    key, _ = _cache_key(architecture, raw, fs, units, None, 0.0)
    return OUT / "detector-cache" / architecture / f"{key}.trace.json.gz"


def _iter_json_array_field(path, field):
    """Yield one top-level JSON array item at a time from a gzip trace."""
    marker = f'"{field}"'
    decoder = json.JSONDecoder()
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        buffer = ""
        while True:
            chunk = stream.read(65536)
            if not chunk:
                raise ValueError(f"Missing JSON trace field {field!r}: {path}")
            buffer += chunk
            location = buffer.find(marker)
            if location >= 0:
                buffer = buffer[location + len(marker):]
                break
            if len(buffer) > len(marker):
                buffer = buffer[-len(marker):]
        while True:
            if not buffer:
                buffer = stream.read(65536)
                if not buffer:
                    raise ValueError(f"Missing JSON array for {field!r}: {path}")
            index = next((i for i, char in enumerate(buffer) if not char.isspace()), None)
            if index is None:
                buffer = ""
                continue
            if buffer[index] != ":":
                raise ValueError(f"Malformed JSON field {field!r}: {path}")
            buffer = buffer[index + 1:]
            break
        while True:
            if not buffer:
                buffer = stream.read(65536)
                if not buffer:
                    raise ValueError(f"Missing JSON array for {field!r}: {path}")
            index = next((i for i, char in enumerate(buffer) if not char.isspace()), None)
            if index is None:
                buffer = ""
                continue
            if buffer[index] != "[":
                raise ValueError(f"Expected JSON array for {field!r}: {path}")
            buffer = buffer[index + 1:]
            break
        position = 0
        while True:
            while position < len(buffer) and (buffer[position].isspace() or buffer[position] == ","):
                position += 1
            if position == len(buffer):
                buffer = stream.read(65536)
                position = 0
                if not buffer:
                    raise ValueError(f"Truncated JSON array for {field!r}: {path}")
                continue
            if buffer[position] == "]":
                return
            try:
                item, consumed = decoder.raw_decode(buffer, position)
            except json.JSONDecodeError:
                chunk = stream.read(65536)
                if not chunk:
                    raise
                if position:
                    buffer = buffer[position:]
                    position = 0
                buffer += chunk
                continue
            yield item
            position = consumed
            if position >= 65536:
                buffer = buffer[position:]
                position = 0


def _trace_is_gzip_complete(path):
    marker_path = _trace_marker_path(path)
    if marker_path.is_file():
        try:
            marker = read(marker_path)
            return (
                marker["status"] == "complete"
                and marker["file_size"] == Path(path).stat().st_size
                and marker["sha256"] == digest(path)
            )
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            return False
    # Legacy small traces can be checked and sealed once. Avoid inflating huge
    # interrupted traces only to discover their absent gzip trailer.
    if not Path(path).is_file() or Path(path).stat().st_size > 8 * 1024 * 1024:
        return False
    try:
        with gzip.open(path, "rb") as stream:
            while stream.read(1024 * 1024):
                pass
    except (OSError, EOFError):
        return False
    _write_trace_marker(path)
    return True


def _trace_decisions_near(path, target_samples, radius):
    targets = sorted(int(sample) for sample in target_samples)
    if not targets:
        return []
    return [
        event
        for event in _iter_json_array_field(path, "threshold_decisions")
        if "sample_local" in event
        and (position := bisect_left(targets, int(event["sample_local"]) - radius)) < len(targets)
        and targets[position] <= int(event["sample_local"]) + radius
    ]


def run_cached(architecture, raw, fs, *, units="mV", adc_mv_per_count=None, adc_offset=0.0, keep_trace=False, decision_samples=(), use_cache=True):
    key, array = _cache_key(architecture, raw, fs, units, adc_mv_per_count, adc_offset)
    folder = OUT / "detector-cache" / architecture
    meta_path, data_path = folder / f"{key}.json", folder / f"{key}.npz"
    trace_path = folder / f"{key}.trace.json.gz"
    if use_cache and meta_path.is_file() and data_path.is_file():
        try:
            meta = read(meta_path)
            with np.load(data_path) as saved:
                fiducials = saved["fiducials"].copy()
            result = Detection(
                architecture=meta["architecture"],
                status=meta["status"],
                fiducials=fiducials,
                runtime_seconds=meta["runtime_seconds"],
                error_type=meta["error_type"],
                error_message=meta["error_message"],
                initialization=meta["initialization"],
                learning_samples=meta["learning_samples"],
                init_context_samples=meta["init_context_samples"],
                initial_state=meta["initial_state"],
                final_state=meta["final_state"],
                local_maxima=meta["local_maxima"],
                backsearch_fiducials=meta["backsearch_fiducials"],
                adc=meta["adc"],
            )
        except (OSError, ValueError, EOFError, KeyError, json.JSONDecodeError):
            result = None
        if result is not None:
            if (keep_trace or decision_samples) and architecture == "wfdb_xqrs_4_3_1_default":
                if not _trace_is_gzip_complete(trace_path):
                    regenerated = _fresh_detection(
                        architecture, array, fs, units=units,
                        adc_mv_per_count=adc_mv_per_count, adc_offset=adc_offset,
                        keep_trace=keep_trace, decision_samples=decision_samples,
                        trace_path=trace_path,
                    )
                    if regenerated.status != result.status or not np.array_equal(regenerated.fiducials, result.fiducials):
                        raise AssertionError(f"Trace regeneration changed cached native output: {architecture}/{key}")
                    result = regenerated
                elif decision_samples:
                    result.decisions = _trace_decisions_near(
                        trace_path, decision_samples, round(FS_TOLERANCE * fs)
                    )
            return result

    result = _fresh_detection(
        architecture, array, fs, units=units,
        adc_mv_per_count=adc_mv_per_count, adc_offset=adc_offset,
        keep_trace=keep_trace, decision_samples=decision_samples,
        trace_path=trace_path,
    )
    if use_cache:
        folder.mkdir(parents=True, exist_ok=True)
        temporary_data = data_path.with_name(data_path.name + ".tmp")
        with temporary_data.open("wb") as stream:
            np.savez_compressed(stream, fiducials=result.fiducials)
        os.replace(temporary_data, data_path)
        meta = details(result)
        meta.pop("decision_counts", None)
        temporary_meta = meta_path.with_name(meta_path.name + ".tmp")
        with temporary_meta.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(safe(meta), stream, indent=2, allow_nan=False)
            stream.write("\n")
        os.replace(temporary_meta, meta_path)
    return result


def _record(identity, cache):
    if identity not in cache:
        while len(cache) >= 2:
            cache.pop(next(iter(cache)))
        cache[identity] = read_known_record(*identity)
    else:
        cache[identity] = cache.pop(identity)
    return cache[identity]


def _eligible_symbol_metrics(refs, symbols, matches, eligible, architecture, mode, record, channel):
    counts = defaultdict(lambda: {"eligible_references": 0, "matched_references": 0})
    for i in eligible:
        symbol = str(symbols[i])
        counts[symbol]["eligible_references"] += 1
        counts[symbol]["matched_references"] += int(i in matches)
    rows = []
    for symbol, result in sorted(counts.items()):
        n, matched = result["eligible_references"], result["matched_references"]
        rows.append(
            {
                "architecture": architecture,
                "mode": mode,
                "record": record,
                "channel": channel,
                "symbol": symbol,
                **result,
                "sensitivity": matched / n if n else None,
                "false_positive_or_ppv_by_symbol": "not attributable from unmatched detections",
            }
        )
    return rows


def _unavailable_symbol_metrics(refs, symbols, eligible, architecture, mode, record, channel, reason):
    counts = Counter(str(symbols[i]) for i in eligible)
    return [
        {
            "architecture": architecture,
            "mode": mode,
            "record": record,
            "channel": channel,
            "symbol": symbol,
            "eligible_references": None,
            "matched_references": None,
            "sensitivity": None,
            "false_positive_or_ppv_by_symbol": "not attributable from unmatched detections",
            "metric_status": "unavailable",
            "unavailable_references": count,
            "unavailable_reason": reason,
        }
        for symbol, count in sorted(counts.items())
    ]


def _metrics_for_detector_status(status, scored_metrics):
    if status in {"success", "success_zero_detections"}:
        return scored_metrics, "scored", 0
    reason = f"detector_status:{status}"
    unavailable = {key: None for key in scored_metrics}
    for key in (
        "sensitivity_unavailable_reason",
        "ppv_unavailable_reason",
        "f1_unavailable_reason",
        "timing_unavailable_reason",
    ):
        if key in unavailable:
            unavailable[key] = reason
    return unavailable, "unavailable", None


def _miss_symbol_recovery(misses, matches):
    counts = defaultdict(lambda: {"misses": 0, "recovered": 0})
    for miss in misses:
        item = counts[str(miss["symbol"])]
        item["misses"] += 1
        item["recovered"] += int(int(miss["reference_index"]) in matches)
    return dict(sorted(counts.items()))


def _detection_rows(architecture, mode, record, channel, symbols, refs, detections, matches, fp_indices, fs):
    matched_detection = {}
    for ref_index, offset in matches.items():
        sample = int(refs[ref_index] + offset)
        matched_detection[sample] = ref_index
    rows = []
    for i, sample in enumerate(np.asarray(detections, dtype=int)):
        ref_index = matched_detection.get(int(sample))
        rows.append(
            {
                "architecture": architecture,
                "mode": mode,
                "record": record,
                "channel": channel,
                "detection_index": i,
                "output_sample": int(sample),
                "detected_qrs_fiducial_sample": int(sample) if mode == "native_qrs_fiducial" else None,
                "localized_beat_extremum_sample": int(sample) if mode == "localized_beat_extremum" else None,
                "output_semantics": mode,
                "matched_reference_index": ref_index,
                "matched_reference_symbol": str(symbols[ref_index]) if ref_index is not None else None,
                "matched_reference_sample": int(refs[ref_index]) if ref_index is not None else None,
                "signed_offset_samples": int(sample - refs[ref_index]) if ref_index is not None else None,
                "signed_offset_ms": (int(sample - refs[ref_index]) * 1000 / fs) if ref_index is not None else None,
                "false_positive": i in set(fp_indices),
            }
        )
    return rows


def _run_full():
    protocol = require_protocol()
    assert protocol["architectures"] == list(ARCHES)
    expected = {
        (row["record"], int(row["channel"])): row for row in csv_read(P2 / "baseline-record-channel.csv")
        if row["database"] == "mitdb"
    }
    inventory = [row for row in read(P2 / "channel-inventory.json") if row["database"] == "mitdb"]
    assert len(inventory) == 96 and len(expected) == 96
    records_cache, full_rows, timing_rows, symbol_rows, detection_rows = {}, [], [], [], []
    localization_rows, recovery_rows, record104_rows = [], [], []
    miss_rows = []
    with gzip.open(OUT.parent / "cycle2" / "below-threshold-reference-analysis.csv.gz", "rt", encoding="utf-8", newline="") as stream:
        miss_rows = list(csv.DictReader(stream))
    miss_by_key = defaultdict(list)
    for row in miss_rows:
        miss_by_key[(row["record"], int(row["channel"]))].append(row)
    assert sum(map(len, miss_by_key.values())) == 8920
    assert len(miss_by_key[("104", 0)]) == 998

    for index, item in enumerate(inventory, 1):
        record, channel, fs = item["record"], int(item["channel"]), float(item["fs"])
        recording, refs, symbols, flutter = _record(("mitdb", record), records_cache)
        raw = np.asarray(recording.p_signal[:, channel], dtype=float)
        unit = recording.units[channel]
        # Frozen-current output is recomputed from the hash-pinned project function
        # and must exactly match the retained Priority #2 per-channel metrics.
        started = time.perf_counter()
        _, frozen_peaks, _ = core(raw, fs)
        frozen_runtime = time.perf_counter() - started
        frozen_metrics, frozen_matches, frozen_fp, frozen_eligible = score(
            refs, frozen_peaks, fs, [(0, len(raw))], flutter
        )
        prior = expected[(record, channel)]
        assert tuple(frozen_metrics[k] for k in ("tp", "fp", "fn")) == tuple(
            int(prior[k]) for k in ("tp", "fp", "fn")
        ), f"Frozen baseline metric drift at {record}/{channel}"
        current_row = {
            **item,
            **frozen_metrics,
            "metric_status": "scored",
            "eligible_references_scored": len(frozen_eligible),
            "unavailable_observed_references": 0,
            "architecture": "frozen_current",
            "mode": "native_project_output",
            "native_fiducial_semantics": "existing project localized beat extrema",
            "detector_status": "success" if len(frozen_peaks) else "success_zero_detections",
            "initialization": "existing project local threshold; no independent adaptive state",
            "initialization_context_samples": None,
            "local_maxima": None,
            "backsearch_count": None,
            "detections": len(frozen_peaks),
            "zero_detections": len(frozen_peaks) == 0,
            "runtime_seconds": frozen_runtime,
            "error_type": None,
            "error_message": None,
        }
        full_rows.append(current_row)
        timing_rows.extend(
            _detection_rows("frozen_current", "native_project_output", record, channel, symbols, refs, frozen_peaks, frozen_matches, frozen_fp, fs)
        )
        symbol_rows.extend(_eligible_symbol_metrics(refs, symbols, frozen_matches, frozen_eligible, "frozen_current", "native_project_output", record, channel))

        arch_results = {"frozen_current": (frozen_peaks, frozen_metrics, frozen_matches, frozen_fp, frozen_eligible, current_row)}
        for architecture in ALT:
            detector = run_cached(architecture, raw, fs, units=unit, keep_trace=True)
            native = detector.fiducials
            if architecture == "wfdb_xqrs_4_3_1_default":
                miss_samples = [int(row["sample"]) for row in miss_by_key[(record, channel)]]
                detector.decisions = _trace_decisions_near(
                    _cached_trace_path(architecture, raw, fs, unit),
                    miss_samples,
                    round(FS_TOLERANCE * fs),
                )
            scored_native_metrics, scored_native_matches, scored_native_fp, native_eligible = score(
                refs, native, fs, [(0, len(raw))], flutter
            )
            native_metrics, metric_status, _ = _metrics_for_detector_status(detector.status, scored_native_metrics)
            if metric_status == "scored":
                native_matches, native_fp = scored_native_matches, scored_native_fp
            else:
                native_matches, native_fp = {}, []
            row = {
                **item,
                **native_metrics,
                "metric_status": metric_status,
                "eligible_references_scored": len(native_eligible) if metric_status == "scored" else None,
                "unavailable_observed_references": len(native_eligible) if metric_status == "unavailable" else 0,
                "architecture": architecture,
                "mode": "native_qrs_fiducial",
                "native_fiducial_semantics": "WFDB QRS detector-native output coordinate; not a validated anatomical R landmark",
                "detector_status": detector.status,
                "initialization": detector.initialization,
                "initialization_context_samples": detector.init_context_samples,
                "local_maxima": detector.local_maxima,
                "backsearch_count": len(detector.backsearch_fiducials),
                "detections": len(native) if metric_status == "scored" else None,
                "zero_detections": detector.status == "success_zero_detections",
                "runtime_seconds": detector.runtime_seconds,
                "error_type": detector.error_type,
                "error_message": detector.error_message,
                "failure_mechanism_counts": json.dumps(detector.final_state.get("decision_counts", {}), sort_keys=True),
                "final_state": json.dumps(detector.final_state, sort_keys=True),
                "adc": json.dumps(detector.adc, sort_keys=True),
            }
            full_rows.append(row)
            timing_rows.extend(_detection_rows(architecture, "native_qrs_fiducial", record, channel, symbols, refs, native, native_matches, native_fp, fs))
            if metric_status == "scored":
                symbol_rows.extend(_eligible_symbol_metrics(refs, symbols, native_matches, native_eligible, architecture, "native_qrs_fiducial", record, channel))
            else:
                symbol_rows.extend(_unavailable_symbol_metrics(refs, symbols, native_eligible, architecture, "native_qrs_fiducial", record, channel, f"detector_status:{detector.status}"))
            detection_rows.extend(_detection_rows(architecture, "native_qrs_fiducial", record, channel, symbols, refs, native, native_matches, native_fp, fs))
            arch_results[architecture] = (native, native_metrics, native_matches, native_fp, native_eligible, detector)

            if metric_status == "scored":
                local, local_status = localize_extrema(raw, fs, native)
                scored_local_metrics, scored_local_matches, scored_local_fp, local_eligible = score(
                    refs, local, fs, [(0, len(raw))], flutter
                ) if local_status.startswith("success") else (metrics(0, 0, len(native_eligible), (), fs), {}, list(range(len(local))), set())
                local_metrics, local_metric_status, _ = _metrics_for_detector_status(local_status, scored_local_metrics)
                if local_metric_status == "scored":
                    local_matches, local_fp = scored_local_matches, scored_local_fp
                else:
                    local_matches, local_fp = {}, []
            else:
                local = np.array([], dtype=np.int64)
                local_status = "not_attempted_due_to_native_detector_failure"
                local_metrics = _metrics_for_detector_status(detector.status, scored_native_metrics)[0]
                local_metric_status = "unavailable"
                local_matches, local_fp, local_eligible = {}, [], native_eligible
            native_used = set(native_matches)
            local_used = set(local_matches)
            timing_rows.extend(_detection_rows(architecture, "localized_beat_extremum", record, channel, symbols, refs, local, local_matches, local_fp, fs))
            if local_metric_status == "scored":
                symbol_rows.extend(_eligible_symbol_metrics(refs, symbols, local_matches, local_eligible, architecture, "localized_beat_extremum", record, channel))
            else:
                symbol_rows.extend(_unavailable_symbol_metrics(refs, symbols, local_eligible, architecture, "localized_beat_extremum", record, channel, f"detector_status:{detector.status}"))
            detection_rows.extend(_detection_rows(architecture, "localized_beat_extremum", record, channel, symbols, refs, local, local_matches, local_fp, fs))
            localization_rows.append(
                {
                    **item,
                    "architecture": architecture,
                    "native_status": detector.status,
                    "localized_status": local_status,
                    "metric_status": metric_status,
                    "unavailable_observed_references": len(native_eligible) if metric_status == "unavailable" else 0,
                    "native_detections": len(native) if metric_status == "scored" else None,
                    "localized_extrema": len(local) if local_metric_status == "scored" else None,
                    "native_matched_references": len(native_used) if metric_status == "scored" else None,
                    "localized_matched_references": len(local_used) if local_metric_status == "scored" else None,
                    "lost_matches_after_localization": len(native_used - local_used) if metric_status == "scored" and local_metric_status == "scored" else None,
                    "gained_matches_after_localization": len(local_used - native_used) if metric_status == "scored" and local_metric_status == "scored" else None,
                    "native_runtime_seconds": detector.runtime_seconds,
                    "native_metrics": json.dumps(native_metrics, sort_keys=True),
                    "localized_metrics": json.dumps(local_metrics, sort_keys=True),
                    "adapter": "frozen ±100 ms local absolute display-filtered extremum relative to ±300 ms local median; no endpoint/threshold/competition rule",
                }
            )
            arch_results[architecture + "_localized"] = (local, local_metrics, local_matches, local_fp, local_eligible, {"native_detector": detector, "local_status": local_status, "metric_status": local_metric_status})

        # Paired outcomes for the preexisting fixed 8,920 current threshold misses.
        for miss in miss_by_key[(record, channel)]:
            reference_index, sample = int(miss["reference_index"]), int(miss["sample"])
            base_matched = reference_index in frozen_matches
            for architecture in ALT:
                native, _, native_matches, native_fp, _, native_detector = arch_results[architecture]
                _, _, localized_matches, localized_fp, _, _ = arch_results[architecture + "_localized"]
                if reference_index in native_matches:
                    native_reason = "matched"
                elif native_detector.status not in {"success", "success_zero_detections"}:
                    native_reason = f"detector_status_unavailable:{native_detector.status}"
                elif architecture == "wfdb_xqrs_4_3_1_default":
                    native_reason = _xqrs_miss_reason([native_detector], reference_index, sample, [(0, len(raw))])
                else:
                    native_reason = "no_native_fiducial_within_frozen_150ms; GQRS wrapper does not expose internal rejection lineage"
                if reference_index in localized_matches:
                    localized_reason = "matched"
                elif native_detector.status not in {"success", "success_zero_detections"}:
                    localized_reason = f"localization_unavailable_due_to_native_detector_status:{native_detector.status}"
                elif reference_index in native_matches:
                    localized_reason = "localized_extremum_moved_outside_frozen_150ms"
                else:
                    localized_reason = f"native_miss_propagated_by_localization: {native_reason}"
                native_available = native_detector.status in {"success", "success_zero_detections"}
                recovery_rows.append(
                    {
                        "record": record,
                        "channel": channel,
                        "symbol": miss["symbol"],
                        "reference_index": reference_index,
                        "reference_sample": sample,
                        "current_detector_stage": "below_threshold",
                        "architecture": architecture,
                        "native_matched": reference_index in native_matches if native_available else None,
                        "native_offset_samples": native_matches.get(reference_index),
                        "native_failure_mechanism": native_reason,
                        "localized_matched": reference_index in localized_matches if native_available else None,
                        "localized_offset_samples": localized_matches.get(reference_index),
                        "localized_failure_mechanism": localized_reason,
                        "native_full_record_false_positives": len(native_fp) if native_available else None,
                        "localized_full_record_false_positives": len(localized_fp) if native_available else None,
                        "current_matched": base_matched,
                        "metric_status": "scored" if native_available else "unavailable",
                        "development_only": True,
                    }
                )

        # Record-104/channel-0 sentinel, all 998 frozen threshold misses.
        if record == "104" and channel == 0:
            for architecture in ARCHES:
                current_or_alt = arch_results[architecture]
                _, result_metrics, matches, fp, _, _ = current_or_alt
                miss_set = miss_by_key[(record, channel)]
                missed = [r for r in miss_set if int(r["reference_index"]) not in matches]
                record104_rows.append(
                    {
                        "architecture": architecture,
                        "mode": "native_qrs_fiducial" if architecture != "frozen_current" else "native_project_output",
                        "record": record,
                        "channel": channel,
                        "eligible_references": len(current_or_alt[4]),
                        "tp": result_metrics["tp"],
                        "fp": result_metrics["fp"],
                        "fn": result_metrics["fn"],
                        "threshold_misses_recovered": len(miss_set) - len(missed),
                        "threshold_misses_remaining": len(missed),
                        "full_record_fp_change_vs_current": result_metrics["fp"] - len(arch_results["frozen_current"][3]),
                        "threshold_miss_symbol_results": json.dumps(_miss_symbol_recovery(miss_set, matches), sort_keys=True),
                        "timing": json.dumps({k: v for k, v in result_metrics.items() if "offset_ms" in k}, sort_keys=True),
                        "runtime_seconds": getattr(current_or_alt[5], "runtime_seconds", current_or_alt[5].get("runtime_seconds") if isinstance(current_or_alt[5], dict) else None),
                        "initialization": getattr(current_or_alt[5], "initialization", "current frozen detector"),
                        "data_role": "exposed development; no record- or symbol-specific rule",
                    }
                )
                if architecture in ALT:
                    local = arch_results[architecture + "_localized"]
                    local_misses = [r for r in miss_set if int(r["reference_index"]) not in local[2]]
                    record104_rows.append(
                        {
                            "architecture": architecture,
                            "mode": "localized_beat_extremum",
                            "record": record,
                            "channel": channel,
                            "eligible_references": len(local[4]),
                            "tp": local[1]["tp"],
                            "fp": local[1]["fp"],
                            "fn": local[1]["fn"],
                            "threshold_misses_recovered": len(miss_set) - len(local_misses),
                            "threshold_misses_remaining": len(local_misses),
                            "full_record_fp_change_vs_current": local[1]["fp"] - len(arch_results["frozen_current"][3]),
                            "threshold_miss_symbol_results": json.dumps(_miss_symbol_recovery(miss_set, local[2]), sort_keys=True),
                            "timing": json.dumps({k: v for k, v in local[1].items() if "offset_ms" in k}, sort_keys=True),
                            "runtime_seconds": local[5]["native_detector"].runtime_seconds,
                            "initialization": local[5]["native_detector"].initialization,
                            "data_role": "exposed development; no record- or symbol-specific rule",
                        }
                    )
        if index % 8 == 0:
            print(f"full native {index}/96 channels", flush=True)

    # Pair record-level rows by pooling channels without cross-channel matching.
    assert len(full_rows) == len(inventory) * len(ARCHES)
    assert len(recovery_rows) == 8920 * len(ALT)
    assert len(record104_rows) == 1 + len(ALT) * 2
    assert len(localization_rows) == len(inventory) * len(ALT)
    record_rows = []
    for (architecture, record), subset in _group(full_rows, ("architecture", "record")):
        scored_channels = [row for row in subset if row["metric_status"] == "scored"]
        complete_record = len(scored_channels) == len(subset)
        tp = sum(int(row["tp"]) for row in scored_channels)
        fp = sum(int(row["fp"]) for row in scored_channels)
        fn = sum(int(row["fn"]) for row in scored_channels)
        record_rows.append(
            {
                "architecture": architecture,
                "mode": "native",
                "record": record,
                "channels": len(subset),
                "scored_channels": len(scored_channels),
                "unavailable_channels": len(subset) - len(scored_channels),
                "metric_status": "scored" if complete_record else "partial_unavailable_channels",
                "unavailable_observed_references": sum(int(row["unavailable_observed_references"] or 0) for row in subset),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "sensitivity": tp / (tp + fn) if complete_record and tp + fn else None,
                "ppv": tp / (tp + fp) if complete_record and tp + fp else None,
                "f1": 2 * tp / (2 * tp + fp + fn) if complete_record and 2 * tp + fp + fn else None,
                "zero_detection_channels": sum(row["detector_status"] == "success_zero_detections" for row in subset),
                "exceptions": sum(row["metric_status"] != "scored" for row in subset),
                "runtime_seconds": sum(float(row["runtime_seconds"]) for row in subset),
                "source_channel_rows": len(subset),
            }
        )
    csv_write(DOCS / "architecture-native-full-results.csv", full_rows)
    csv_write(DOCS / "architecture-native-record-results.csv", record_rows)
    csv_write(DOCS / "architecture-native-symbol-results.csv", symbol_rows)
    csv_write(DOCS / "architecture-native-timing.csv", timing_rows)
    csv_write(OUT / "architecture-native-detection-details.csv.gz", detection_rows)
    csv_write(DOCS / "architecture-localization-results.csv", localization_rows)
    csv_write(DOCS / "architecture-current-threshold-miss-recovery.csv", recovery_rows)
    csv_write(DOCS / "architecture-record104-results.csv", record104_rows)
    timeout_rows = [row for row in full_rows if row["detector_status"] == "execution_timeout"]
    save(DOCS / "architecture-native-complete.json", {"status": "passed", "record_channel_architecture_rows": len(full_rows), "unique_record_channels": len(inventory), "architectures": list(ARCHES), "baseline_reconciled_to_priority2": True, "below_threshold_reference_rows_per_architecture": len(recovery_rows) // len(ALT), "detector_execution_timeouts": len(timeout_rows), "timeout_observed_references_unscored": sum(int(row["unavailable_observed_references"] or 0) for row in timeout_rows), "timeouts_scored_as_zero_detections": False, "xqrs_full_internal_traces": "backend/research/results/priority2r/architecture-cycle/detector-cache/wfdb_xqrs_4_3_1_default/*.trace.json.gz", "gqrs_traceability": "official wrapper returns output coordinates only; no internal decision trace exposed"})


def _group(rows, keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in keys)].append(row)
    return [(key, value) for key, value in sorted(groups.items())]


def _complement_spans(n, gaps):
    spans, cursor = [], 0
    for start, end in sorted((int(a), int(b)) for a, b in gaps):
        if not 0 <= cursor <= start < end <= n:
            raise ValueError("Invalid frozen gap geometry")
        if start > cursor:
            spans.append((cursor, start))
        cursor = end
    if cursor < n:
        spans.append((cursor, n))
    return spans


def _offset_metrics(reference, detections, matches, fs):
    values = list(matches.values())
    return metrics(len(matches), 0, max(0, len(reference) - len(matches)), values, fs)


def _localize_spans(raw, fs, starts_and_results):
    peaks, spans, statuses = [], [], []
    for start, end, native in starts_and_results:
        if native.status not in {"success", "success_zero_detections"}:
            statuses.append({"start": start, "end": end, "status": native.status})
            continue
        local, status = localize_extrema(raw[start:end], fs, native.fiducials)
        statuses.append({"start": start, "end": end, "status": status, "detections": len(local)})
        if status.startswith("success"):
            peaks.extend((local + start).tolist())
            spans.append((start, end))
    return np.asarray(sorted(peaks), dtype=np.int64), spans, statuses


def _run_gaps():
    require_protocol()
    cases = read(P2 / "gap-manifest.json")
    assert len(cases) == 592
    boundary_pairs = csv_read(C2 / "boundary-failure-attribution.csv")
    boundary_by_case = defaultdict(list)
    for row in boundary_pairs:
        boundary_by_case[row["representative_case"]].append(row)
    records_cache = {}
    full_detection = defaultdict(dict)
    for row in csv_read(DOCS / "architecture-native-full-results.csv"):
        if row["architecture"] in ALT:
            key = (row["architecture"], row["record"], int(row["channel"]))
            full_detection[key] = row
    # Reload full-record detections by calling the content-addressed cache.
    for key in list(full_detection):
        architecture, record, channel = key
        full_row = full_detection[key]
        if full_row["detector_status"] not in {"success", "success_zero_detections"}:
            # A stale cache must not turn a full-record timeout into zero beats.
            full_detection[key] = _full_detection_from_canonical_row(full_row)
            continue
        recording, refs, symbols, flutter = _record(("mitdb", record), records_cache)
        raw = np.asarray(recording.p_signal[:, channel], dtype=float)
        cached_result = run_cached(architecture, raw, recording.fs, units=recording.units[channel])
        full_detection[key] = _full_detection_from_canonical_row(full_row, cached_result)

    p2_gap_baseline = {
        row["case_id"]: row for row in csv_read(P2 / "gap-case-metrics.csv")
    }
    assert len(p2_gap_baseline) == 592
    case_rows, short_rows, boundary_rows = [], [], []
    boundary_summary = defaultdict(lambda: {"pairs": 0, "tp": 0, "fn": 0, "fp": 0, "detections": 0, "seconds": 0.0})
    boundary_case_seen = set()
    short_span_baseline = {
        row["case_id"]: row for row in csv_read(ROOT / "docs/priority2r/phase2/short-span-development.csv")
        if row["variant"] == "baseline"
    }
    boundary_case_ids = set(boundary_by_case)
    assert len(boundary_pairs) == 200 and boundary_case_ids <= {case["case_id"] for case in cases}

    for case_index, case in enumerate(cases, 1):
        record, channel, fs = case["record"], int(case["channel"]), float(case["fs"])
        recording, refs, symbols, flutter = _record(("mitdb", record), records_cache)
        raw = np.asarray(recording.p_signal[:, channel], dtype=float)
        gaps = case["gaps"]
        spans = _complement_spans(len(raw), gaps)
        baseline = p2_gap_baseline[case["case_id"]]
        baseline_processable_spans = []
        for span_start, span_end in spans:
            try:
                filter_signal(raw[span_start:span_end], fs, ProcessingConfig())
                baseline_processable_spans.append((span_start, span_end))
            except ValueError as exc:
                if "padlen" not in str(exc).lower():
                    raise
        case_rows.append(
            {
                **case,
                "architecture": "frozen_current",
                "mode": "native_project_output",
                "detector_status": "retained_frozen_priority2_gap_result",
                "processable_spans": len(baseline_processable_spans),
                "unprocessable_spans": len(spans) - len(baseline_processable_spans),
                "references_excluded_by_gaps": int(baseline["excluded_references"]),
                "observed_unprocessable_references": int(baseline["unavailable_observed_references"]),
                "tp": int(baseline["tp"]), "fp": int(baseline["fp"]), "fn": int(baseline["fn"]),
                "sensitivity": float(baseline["sensitivity"]), "ppv": float(baseline["ppv"]), "f1": float(baseline["f1"]),
                "lost_vs_own_full_record": int(baseline["lost_matches"]),
                "gained_vs_own_full_record": int(baseline["gained_matches"]),
                "initialization": "current frozen detector span-local policy",
                "runtime_seconds": float(baseline["runtime_seconds"]),
                "data_role": "exposed development",
            }
        )

        for architecture in ALT:
            native_peaks, successful_spans, span_statuses, span_summaries = [], [], [], []
            early_tp = early_fp = early_fn = 0
            for start, end in spans:
                target_local_samples = [
                    int(row["sample"]) - start for row in boundary_by_case.get(case["case_id"], [])
                    if start <= int(row["sample"]) < end
                ]
                result = run_cached(
                    architecture,
                    raw[start:end],
                    fs,
                    units=recording.units[channel],
                    decision_samples=target_local_samples if architecture == "wfdb_xqrs_4_3_1_default" else (),
                )
                span_statuses.append({"start": start, "end": end, **result.summary()})
                span_summaries.append(result)
                if result.status in {"success", "success_zero_detections"}:
                    successful_spans.append((start, end))
                    native_peaks.extend((result.fiducials + start).tolist())
                    early_end = min(end, start + round(5 * fs))
                    early_peaks = result.fiducials[(result.fiducials + start) < early_end] + start
                    e_metrics, _, _, _ = score(refs, early_peaks, fs, [(start, early_end)], flutter)
                    early_tp += e_metrics["tp"]
                    early_fp += e_metrics["fp"]
                    early_fn += e_metrics["fn"]
                if case.get("family") == "short_span" and start <= int(case["anchor_sample"]) < end:
                    local_refs = [i for i, sample in enumerate(refs) if start <= sample < end]
                    local_metrics, local_matches, _, local_eligible = score(refs, result.fiducials + start, fs, [(start, end)], flutter) if result.status in {"success", "success_zero_detections"} else ({"tp": 0, "fp": 0, "fn": 0}, {}, [], set())
                    short_rows.append(
                        {
                            "case_id": case["case_id"], "architecture": architecture, "span_start": start, "span_end": end,
                            "span_samples": end - start, "span_seconds": (end - start) / fs,
                            "detector_status": result.status, "initialization": result.initialization,
                            "learning_beats": len(result.learning_samples), "init_context_samples": result.init_context_samples,
                            "native_decisions_emitted": len(result.fiducials), "eligible_observed_references": len(local_eligible),
                            "matched_references": local_metrics["tp"], "false_detections": local_metrics["fp"],
                            "unmatched_observed_references": local_metrics["fn"],
                            "short_span_reference_indices": json.dumps(local_refs), "error_type": result.error_type,
                            "error_message": result.error_message,
                        }
                    )
            native = np.asarray(sorted(native_peaks), dtype=np.int64)
            full = full_detection[(architecture, record, channel)]
            if full.status in {"success", "success_zero_detections"}:
                _, full_matches, _, _ = score(refs, full.fiducials, fs, [(0, len(raw))], flutter)
                full_comparison_status = "available"
            else:
                full_matches = set()
                full_comparison_status = f"unavailable_full_record_detector_status:{full.status}"
            native_metrics, matches, fp_indices, eligible = score(refs, native, fs, successful_spans, flutter)
            excluded = inside(refs, gaps)
            observed_ref_set = {
                i for i, sample in enumerate(refs)
                if any(start <= sample < end for start, end in spans) and not inside(np.asarray([sample]), flutter)[0]
            }
            processable_ref_set = set(eligible)
            unprocessable_refs = len(observed_ref_set - processable_ref_set)
            local, local_spans, local_statuses = _localize_spans(
                raw, fs, [(start, end, result) for (start, end), result in zip(spans, span_summaries, strict=True)]
            )
            local_metrics, local_matches, local_fp, local_eligible = score(refs, local, fs, local_spans, flutter)
            row_base = {
                **case,
                "architecture": architecture,
                "detector_status": "success" if successful_spans else "all_spans_unavailable",
                "processable_spans": len(successful_spans),
                "unprocessable_spans": len(spans) - len(successful_spans),
                "references_excluded_by_gaps": int(excluded.sum()),
                "observed_unprocessable_references": unprocessable_refs,
                "full_record_comparison_status": full_comparison_status,
                "initialization": json.dumps([x.initialization for x in span_summaries]),
                "learning_successful_spans": sum(x.initialization == "learned" for x in span_summaries),
                "initialization_fallback_spans": sum(x.initialization == "default_fallback" for x in span_summaries),
                "early_first_5_seconds_tp": early_tp,
                "early_first_5_seconds_fp": early_fp,
                "early_first_5_seconds_fn": early_fn,
                "native_lost_vs_own_full_record": _full_match_changes(full.status, full_matches, matches, eligible)[0],
                "native_gained_vs_own_full_record": _full_match_changes(full.status, full_matches, matches, eligible)[1],
                "native_fiducials": len(native),
                "native_runtime_seconds": sum(x.runtime_seconds for x in span_summaries),
                "span_statuses": json.dumps(span_statuses, sort_keys=True),
                "development_only": True,
            }
            case_rows.append({**row_base, "mode": "native_qrs_fiducial", **native_metrics, "false_detections": native_metrics["fp"], "unmatched_observed_references": native_metrics["fn"]})
            case_rows.append(
                {
                    **row_base,
                    "mode": "localized_beat_extremum",
                    **local_metrics,
                    "false_detections": local_metrics["fp"],
                    "unmatched_observed_references": local_metrics["fn"],
                    "localized_fiducials": len(local),
                    "localized_processable_spans": len(local_spans),
                    "localization_span_statuses": json.dumps(local_statuses, sort_keys=True),
                    "localized_lost_vs_own_full_record": _full_match_changes(full.status, full_matches, local_matches, local_eligible)[0],
                    "localized_gained_vs_own_full_record": _full_match_changes(full.status, full_matches, local_matches, local_eligible)[1],
                }
            )

            for mode, mode_matches, mode_metrics, mode_fp, mode_eligible in (
                ("native_qrs_fiducial", matches, native_metrics, fp_indices, eligible),
                ("localized_beat_extremum", local_matches, local_metrics, local_fp, local_eligible),
            ):
                for sentinel in boundary_by_case.get(case["case_id"], []):
                    ref_index = int(sentinel["reference_index"])
                    if ref_index not in mode_eligible:
                        reason = "boundary_span_numerically_unavailable_or_reference_not_observed"
                    elif ref_index in mode_matches:
                        reason = "matched"
                    elif architecture == "wfdb_xqrs_4_3_1_default":
                        sample = int(refs[ref_index])
                        if mode == "localized_beat_extremum" and ref_index in matches:
                            reason = "localized_extremum_moved_outside_frozen_150ms"
                        else:
                            reason = _xqrs_miss_reason(span_summaries, ref_index, sample, spans)
                    else:
                        if mode == "localized_beat_extremum" and ref_index in matches:
                            reason = "localized_extremum_moved_outside_frozen_150ms"
                        else:
                            reason = "no_native_fiducial_within_frozen_150ms; GQRS wrapper does not expose internal rejection lineage"
                    key = (architecture, mode)
                    acc = boundary_summary[key]
                    acc["pairs"] += 1
                    acc["tp"] += int(ref_index in mode_matches)
                    acc["fn"] += int(ref_index in mode_eligible and ref_index not in mode_matches)
                    case_key = (architecture, mode, case["case_id"])
                    if case_key not in boundary_case_seen:
                        acc["fp"] += int(mode_metrics["fp"])
                        acc["detections"] += len(mode_matches) + mode_metrics["fp"]
                        acc["seconds"] += sum(end - start for start, end in successful_spans) / fs
                        boundary_case_seen.add(case_key)
                    boundary_rows.append(
                        {
                            "architecture": architecture,
                            "mode": mode,
                            "case_id": case["case_id"],
                            "record": record,
                            "channel": channel,
                            "reference_index": ref_index,
                            "sample": int(refs[ref_index]),
                            "symbol": str(symbols[ref_index]),
                            "new_boundary_distance_samples": integer_sample(sentinel["new_boundary_distance_samples"]),
                            "matched": ref_index in mode_matches,
                            "offset_samples": mode_matches.get(ref_index),
                            "failure_reason": reason,
                            "case_false_positives_full_observed_record": mode_metrics["fp"],
                            "case_detection_count": len(mode_matches) + mode_metrics["fp"],
                            "processable_spans": len(successful_spans),
                            "initialization_by_span": json.dumps([x.initialization for x in span_summaries]),
                            "repeated_gap_descendant_pair": True,
                        }
                    )
            trace_dir = OUT / "span-traces" / architecture
            trace_dir.mkdir(parents=True, exist_ok=True)
            trace_path = trace_dir / f"{case['case_id']}.json.gz"
            if not trace_path.exists():
                save_gz_json(trace_path, {"spans": span_statuses, "localization": local_statuses})
        if case_index % 24 == 0:
            print(f"gap architectures {case_index}/592 cases", flush=True)

    csv_write(DOCS / "architecture-gap-results.csv", case_rows)
    csv_write(DOCS / "architecture-boundary-results.csv", boundary_rows)
    assert len(case_rows) == len(cases) * (1 + 2 * len(ALT))
    assert len(boundary_rows) == len(boundary_pairs) * len(ALT) * 2
    for case_id, item in short_span_baseline.items():
        case = next(row for row in cases if row["case_id"] == case_id)
        island = next((pair for pair in _complement_spans(len(_record(("mitdb", case["record"]), records_cache)[0].p_signal), case["gaps"]) if pair[0] <= int(case["anchor_sample"]) < pair[1]), None)
        if island is None:
            continue
        short_rows.append(
            {
                "case_id": case_id, "architecture": "frozen_current", "mode": "native_project_output",
                "span_start": island[0], "span_end": island[1], "span_samples": int(item["island_samples"]),
                "span_seconds": int(item["island_samples"]) / float(case["fs"]),
                "detector_status": item["processing_reason"] or ("success" if item["processable"] == "True" else "observed_unavailable"),
                "initialization": "current frozen detector local operation",
                "learning_beats": None, "init_context_samples": None, "native_decisions_emitted": item["returned_peaks"],
                "eligible_observed_references": item["eligible_references"], "matched_references": item["matched"],
                "false_detections": None, "unmatched_observed_references": None,
                "scientific_sufficiency": item["scientifically_sufficient_context"],
            }
        )
    csv_write(DOCS / "architecture-short-span-results.csv", short_rows)
    boundary_summary_rows = []
    for (architecture, mode), values in sorted(boundary_summary.items()):
        boundary_summary_rows.append(
            {
                "architecture": architecture,
                "mode": mode,
                **values,
                "sensitivity": values["tp"] / (values["tp"] + values["fn"]) if values["tp"] + values["fn"] else None,
                "ppv": values["tp"] / (values["tp"] + values["fp"]) if values["tp"] + values["fp"] else None,
                "false_detections_per_observed_hour": values["fp"] / (values["seconds"] / 3600) if values["seconds"] else None,
                "denominator_note": "FP is detector-level unmatched output across each selected complete gap case; case windows are repeated engineering descendants, not independent subjects.",
            }
        )
    csv_write(DOCS / "architecture-boundary-summary.csv", boundary_summary_rows)
    save(DOCS / "architecture-gap-complete.json", {"status": "passed", "cases": len(cases), "boundary_pairs": len(boundary_rows), "short_span_rows": len(short_rows), "span_state_resets": True, "cross_gap_signal_or_state_access": False})


def _xqrs_miss_reason(span_results, reference_index, sample, spans):
    for (start, end), result in zip(spans, span_results, strict=True):
        if not start <= sample < end:
            continue
        if result.status not in {"success", "success_zero_detections"}:
            return f"{result.status}; XQRS {result.error_type or ''}"
        near = [x for x in result.decisions if "decision" in x and abs(start + x["sample_local"] - sample) <= round(FS_TOLERANCE * 360)]
        if not near:
            return "no_MWI_local_peak_within_frozen_150ms"
        counts = defaultdict(int)
        for event in near:
            if "decision_counts_by_reason" in event:
                for reason, count in event["decision_counts_by_reason"].items():
                    counts[reason] += int(count)
            else:
                counts[event["decision"]] += 1
        if set(counts) == {"refractory_rejection"}:
            return "refractory_rejection"
        if set(counts) == {"adaptive_threshold_rejection"}:
            return "adaptive_threshold_rejection"
        if counts.get("t_wave_rejection", 0):
            return "t_wave_rejection"
        return "detected_QRS_fiducial_outside_frozen_match_or_competing_decisions"
    return "reference_not_in_processable_observed_span"


def _run_context():
    require_protocol()
    verify_context_design()
    picks = csv_read(C2 / "boundary-context-selection.csv")
    inputs = csv_read(C2 / "short-span-context-results.csv")
    assert len(picks) == 330 and len(inputs) == 11880
    selected = {(r["record"], int(r["channel"]), int(r["sample"])): r for r in picks}
    cache, rows = {}, []
    for idx, item in enumerate(inputs, 1):
        record, channel = item["record"], int(item["channel"])
        sample, start, end = int(item["sample"]), int(item["original_start"]), int(item["original_end"])
        recording, refs, _, flutter = _record(("mitdb", record), cache)
        raw = np.asarray(recording.p_signal[:, channel], dtype=float)[start:end]
        context_refs = refs
        for architecture in ALT:
            detector = run_cached(architecture, raw, recording.fs, units=recording.units[channel], use_cache=False)
            detected = detector.fiducials + start
            metrics_native, matches, fp, eligible = score(context_refs, detected, recording.fs, [(start, end)], flutter)
            target_indices = np.flatnonzero(refs == sample)
            target_idx = int(target_indices[0]) if len(target_indices) else None
            local, local_status = localize_extrema(raw, recording.fs, detector.fiducials) if detector.status in {"success", "success_zero_detections"} else (np.array([], dtype=np.int64), detector.status)
            local = local + start
            if local_status.startswith("success"):
                local_metrics, local_matches, local_fp, local_eligible = score(refs, local, recording.fs, [(start, end)], flutter)
            else:
                local_metrics, local_matches, local_fp, local_eligible = {"tp": 0, "fp": 0, "fn": len(eligible)}, {}, [], set()
            selected_row = selected[(record, channel, sample)]
            for mode, output, result_metrics, result_matches, result_fp, result_eligible, status in (
                ("native_qrs_fiducial", detected, metrics_native, matches, fp, eligible, detector.status),
                ("localized_beat_extremum", local, local_metrics, local_matches, local_fp, local_eligible, local_status),
            ):
                rows.append(
                    {
                        **selected_row,
                        "architecture": architecture,
                        "mode": mode,
                        "detector_status": status,
                        "span_start": start,
                        "span_end": end,
                        "span_samples": end - start,
                        "span_seconds": (end - start) / recording.fs,
                        "filter_numerically_processable_from_cycle2": item["filter_processable"],
                        "initialization": detector.initialization,
                        "learning_beats": len(detector.learning_samples),
                        "init_context_samples": detector.init_context_samples,
                        "native_output_count": len(detector.fiducials),
                        "output_count": len(output),
                        "eligible_references_in_window": len(result_eligible),
                        "target_reference_index": target_idx,
                        "target_matched": target_idx in result_matches if target_idx is not None else False,
                        "target_offset_samples": result_matches.get(target_idx) if target_idx is not None else None,
                        "tp": result_metrics["tp"], "fp": result_metrics["fp"], "fn": result_metrics["fn"],
                        "timing_p50_ms": result_metrics.get("signed_offset_ms_p50"),
                        "error_type": detector.error_type,
                        "error_message": detector.error_message,
                        "reference_labels_passed_to_inference": False,
                        "opposite_side_samples_accessed": False,
                        "data_role": "exposed MIT-BIH development only",
                    }
                )
        if idx % 600 == 0:
            print(f"same-side context {idx}/11880 strata/context rows", flush=True)
    csv_write(DOCS / "architecture-context-results.csv", rows)
    assert len(rows) == len(inputs) * len(ALT) * 2
    # The unique short-span table is selected from the frozen development short-span
    # cases and retains every generated observed island without inferring a cutoff.
    short_cases = {row["case_id"] for row in read(P2 / "gap-manifest.json") if row.get("family") == "short_span"}
    short = [row for row in rows if row.get("case_id") in short_cases]
    if short:
        csv_write(DOCS / "architecture-context-short-span-results.csv", short)
    save(DOCS / "architecture-context-complete.json", {"status": "passed", "context_pairs": len(inputs), "strata": len(picks), "architecture_mode_rows": len(rows), "short_span_context_rows": len(short), "no_minimum_context_inferred": True})


def _run_nstdb():
    require_protocol()
    inventory = [row for row in read(P2 / "channel-inventory.json") if row["database"] == "nstdb"]
    intervals = read(P2 / "nstdb-intervals.json")
    expected = csv_read(P2 / "nstdb-interval-metrics.csv")
    baseline = {(row["record"], int(row["channel"]), int(row["start"]), int(row["end"])): row for row in expected}
    cache, rows = {}, []
    assert len(inventory) == 24
    for item in inventory:
        record, channel, fs = item["record"], int(item["channel"]), float(item["fs"])
        recording, refs, _, flutter = _record(("nstdb", record), cache)
        raw = np.asarray(recording.p_signal[:, channel], dtype=float)
        # Frozen-current rows are carried from Priority #2's completed NSTDB run.
        for interval in (x for x in intervals if x["record"] == record):
            key = (record, channel, int(interval["start"]), int(interval["end"]))
            prior = baseline[key]
            rows.append(
                {
                    "architecture": "frozen_current", "mode": "native_project_output",
                    **interval, "channel": channel, "lead": item["lead"], "fs": fs,
                    **{key_name: prior[key_name] for key_name in ("tp", "fp", "fn", "sensitivity", "ppv", "f1", "signed_offset_ms_p50", "absolute_offset_ms_p50")},
                    "detector_status": "retained_frozen_priority2_nstdb_result", "runtime_seconds": prior["full_record_runtime_seconds"],
                    "data_role": "two-parent exposed development; not population validation",
                }
            )
        for architecture in ALT:
            detector = run_cached(architecture, raw, fs, units=recording.units[channel], keep_trace=True)
            local, local_status = localize_extrema(raw, fs, detector.fiducials) if detector.status in {"success", "success_zero_detections"} else (np.array([], dtype=np.int64), detector.status)
            for mode, detections, mode_status in (
                ("native_qrs_fiducial", detector.fiducials, detector.status),
                ("localized_beat_extremum", local, local_status),
            ):
                for interval in (x for x in intervals if x["record"] == record):
                    start, end = int(interval["start"]), int(interval["end"])
                    metric_values, matches, fp, eligible = score(refs, detections, fs, [(start, end)], flutter)
                    rows.append(
                        {
                            "architecture": architecture, "mode": mode, **interval,
                            "channel": channel, "lead": item["lead"], "fs": fs,
                            **metric_values, "evaluable_references": len(eligible), "detections": len(matches) + len(fp),
                            "detector_status": mode_status, "initialization": detector.initialization,
                            "initialization_context_samples": detector.init_context_samples,
                            "runtime_seconds": detector.runtime_seconds,
                            "error_type": detector.error_type, "error_message": detector.error_message,
                            "adc": json.dumps(detector.adc, sort_keys=True),
                            "data_role": "two-parent exposed development; not population validation",
                        }
                    )
    csv_write(DOCS / "architecture-nstdb-results.csv", rows)
    assert len(rows) == len(expected) * (1 + 2 * len(ALT))
    save(DOCS / "architecture-nstdb-complete.json", {"status": "passed", "channels": len(inventory), "intervals": len(rows), "parents": ["118", "119"], "new_noise_synthesis": False})


def _run_engineering():
    require_protocol()
    rows, rates = [], (250, 360, 500)
    for fs in rates:
        fs = float(fs)
        t = np.arange(round(20 * fs), dtype=float) / fs
        pulse_train = sum(
            (np.exp(-0.5 * ((t - second) / 0.014) ** 2) - 0.55 * np.exp(-0.5 * ((t - second - 0.025) / 0.018) ** 2) for second in np.arange(1.0, 19.0, 1.0)),
            start=np.zeros_like(t),
        )
        signals = {
            "qrs_like_deterministic_pulse_train_mV": pulse_train,
            "flat_finite": np.ones(20 * int(fs), dtype=float) * 0.25,
            "near_flat_finite": 0.25 + 1e-12 * np.sin(2 * np.pi * t),
            "extremely_low_amplitude": pulse_train * 1e-10,
            "high_finite_amplitude": pulse_train * 1e6,
        }
        for name, values in signals.items():
            for architecture in ALT:
                first = detect_with_units(architecture, values, fs, units="mV")
                second = detect_with_units(architecture, values, fs, units="mV")
                deterministic = np.array_equal(first.fiducials, second.fiducials) and first.status == second.status
                rows.append(
                    {
                        "architecture": architecture,
                        "sampling_rate_hz": fs,
                        "signal_case": name,
                        "samples": len(values),
                        "status": first.status,
                        "deterministic_rerun": deterministic,
                        "output_count": len(first.fiducials),
                        "coordinates_inside_source_grid": bool(np.all((first.fiducials >= 0) & (first.fiducials < len(values)))),
                        "initialization": first.initialization,
                        "init_context_samples": first.init_context_samples,
                        "runtime_seconds": first.runtime_seconds,
                        "error_type": first.error_type,
                        "error_message": first.error_message,
                        "expected_engineering_events": 18 if name == "qrs_like_deterministic_pulse_train_mV" else None,
                        "interpretation": "engineering only; no clinical detection claim",
                    }
                )
        for n in (0, 1, 8, 15, 28, 57):
            values = np.zeros(n, dtype=float)
            for architecture in ALT:
                result = detect_with_units(architecture, values, fs, units="mV")
                rows.append(
                    {
                        "architecture": architecture, "sampling_rate_hz": fs,
                        "signal_case": "shortest_numerical_inputs", "samples": n,
                        "status": result.status, "deterministic_rerun": None,
                        "output_count": len(result.fiducials),
                        "coordinates_inside_source_grid": bool(np.all((result.fiducials >= 0) & (result.fiducials < n))),
                        "initialization": result.initialization, "init_context_samples": result.init_context_samples,
                        "runtime_seconds": result.runtime_seconds, "error_type": result.error_type,
                        "error_message": result.error_message, "expected_engineering_events": None,
                        "interpretation": "numeric processability only; not a minimum context or clinical result",
                    }
                )
    csv_write(DOCS / "architecture-engineering-results.csv", rows)
    assert len(rows) == 66
    save(DOCS / "architecture-engineering-complete.json", {"status": "passed", "rates_hz": list(rates), "cases": len(rows), "clinical_validation_claim": False})


def _write_candidate_registry():
    require_protocol()
    full = csv_read(DOCS / "architecture-native-full-results.csv")
    gaps = csv_read(DOCS / "architecture-gap-results.csv")
    boundary = csv_read(DOCS / "architecture-boundary-summary.csv")
    nstdb = csv_read(DOCS / "architecture-nstdb-results.csv")
    engineering = csv_read(DOCS / "architecture-engineering-results.csv")
    all_arch = {row["architecture"] for row in full}
    assert all_arch == set(ARCHES)
    registry = {
        "status": "complete",
        "candidate_count": 0,
        "candidate_limit": 3,
        "candidates": [],
        "architecture_decisions": {
            "wfdb_xqrs_4_3_1_default": "benchmark_complete; candidate decision documented after multidimensional tradeoffs",
            "wfdb_gqrs_4_3_1_default": "benchmark_complete; candidate decision documented after multidimensional tradeoffs",
            "architecture_c": "NOT ELIGIBLE — IMPLEMENTATION PROVENANCE INSUFFICIENT",
        },
        "full_record_rows": len(full), "gap_rows": len(gaps), "boundary_rows": len(boundary),
        "nstdb_rows": len(nstdb), "engineering_rows": len(engineering),
        "candidate_lock": False, "phase4": False, "production": False,
        "no_architecture_added_after_scoring": True,
    }
    save(DOCS / "architecture-candidate-registry.json", registry)


def run(stage):
    require_protocol()
    stages = {
        "full": _run_full,
        "gaps": _run_gaps,
        "context": _run_context,
        "nstdb": _run_nstdb,
        "engineering": _run_engineering,
        "registry": _write_candidate_registry,
    }
    if stage == "all":
        for name in ("full", "gaps", "context", "nstdb", "engineering", "registry"):
            stages[name]()
    else:
        stages[stage]()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("full", "gaps", "context", "nstdb", "engineering", "registry", "all"))
    run(parser.parse_args().stage)
