"""Bounded, resumable Phase 4R runner for exposed engineering replay only."""

from __future__ import annotations

import csv
import ctypes
import hashlib
import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable
from ctypes import wintypes
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import wfdb

from research.priority2 import evaluation
from research.priority2r_phase4 import run as legacy
from research.priority2r_phase4.acquire import DATA, RECORDS
from research.priority2r_phase4.setup import OUT, ROOT
from research.priority2r_phase4r.trace_audit import (
    DecisionFingerprinter,
    changed_decision_rows,
    differing_samples,
)
from research.priority2r_xqrs_integration.study import run_xqrs

PHASE4R_OUT = ROOT / "backend/research/results/priority2r/phase4r"
PROTOCOL_PATH = OUT / "phase4-validation-protocol.json"
MANIFEST_PATH = OUT / "phase4-incart-manifest.json"
ROLE_PATH = OUT / "phase4-data-role.json"
SOURCE_PATHS = (
    "backend/research/priority2r_phase4r/runner.py",
    "backend/research/priority2r_phase4r/worker.py",
    "backend/research/priority2r_phase4r/trace_audit.py",
    "backend/research/priority2r_phase4r/equivalence.py",
    "backend/research/priority2r_phase4/setup.py",
    "backend/research/priority2r_phase4/acquire.py",
    "backend/research/priority2r_phase4/manifest.py",
    "backend/research/priority2r_phase4/run.py",
    "backend/research/priority2r_phase4/analyze.py",
    "backend/research/priority2r_phase4/report.py",
    "backend/research/priority2r_phase4/freeze.py",
    "backend/research/priority2/evaluation.py",
    "backend/research/priority2r_architecture/detectors.py",
    "backend/research/priority2r_xqrs_integration/study.py",
    "backend/app/processing/filters.py",
    "backend/app/processing/peaks.py",
    "backend/app/processing/preprocessing.py",
    "backend/app/models.py",
    "backend/.venv/Lib/site-packages/wfdb/processing/qrs.py",
)
OK = {"success", "success_zero_detections"}
MAX_ACTIVE_RECORD_WORKERS = 1
MEMORY_CSV_FIELDS = (
    "run_id", "sample_kind", "record", "utc_epoch_seconds", "elapsed_seconds",
    "parent_pid", "worker_pid", "parent_rss_bytes", "parent_vms_bytes",
    "worker_rss_bytes", "worker_vms_bytes", "aggregate_rss_bytes",
    "available_system_bytes", "total_system_bytes", "active_workers", "lead",
    "algorithm", "stage", "signal_nbytes", "detector_input_nbytes",
    "parent_handle_count", "parent_thread_count",
)


class _ProcessMemoryCounters(ctypes.Structure):
    """Stable Windows PROCESS_MEMORY_COUNTERS layout shared by every sample."""

    _fields_ = [
        ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


class _MemoryStatusEx(ctypes.Structure):
    """Stable Windows MEMORYSTATUSEX layout shared by every sample."""

    _fields_ = [
        ("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


_PROCESS_MEMORY_COUNTERS_POINTER = ctypes.POINTER(_ProcessMemoryCounters)
_MEMORY_STATUS_EX_POINTER = ctypes.POINTER(_MemoryStatusEx)
_WINDOWS_MEMORY_API: tuple[object, object] | None = None
_WINDOWS_MEMORY_API_LOCK = threading.Lock()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha256(value: object) -> str:
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def atomic_write_json(path: Path, value: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    with temp.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    for attempt in range(20):
        try:
            os.replace(temp, path)
            break
        except PermissionError:
            if os.name != "nt" or attempt == 19:
                raise
            time.sleep(0.01)
    return sha256_file(path)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_execution_identity(
    *, include_resource_protocol: bool = True,
    phase4r_output_root: Path = PHASE4R_OUT,
) -> dict:
    """Verify frozen science/data identity, then hash every active runner input."""
    protocol = _read_json(PROTOCOL_PATH)
    manifest = _read_json(MANIFEST_PATH)
    role = _read_json(ROLE_PATH)
    old_freeze = _read_json(OUT / "phase4-execution-freeze.json")
    assert role["validation_data_now_exposed"] is True
    role_label = role["role"].replace("\u00e2\u20ac\u201d", "\u2014")
    assert role_label == "EXTERNAL VALIDATION \u2014 NOW EXPOSED"
    assert old_freeze["protocol_sha256"] == sha256_file(PROTOCOL_PATH)
    assert old_freeze["dataset_manifest_sha256"] == sha256_file(MANIFEST_PATH)
    assert protocol["candidate"]["id"] == "R2R-C03"
    assert protocol["candidate"]["configuration_sha256"] == (
        "97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a"
    )
    assert protocol["matching"]["sha256"] == (
        "dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49"
    )
    expected = protocol["candidate"]["source_sha256_by_path"]
    protected_candidate_paths = (
        "backend/.venv/Lib/site-packages/wfdb/processing/qrs.py",
        "backend/research/priority2/evaluation.py",
        "backend/research/priority2r_architecture/detectors.py",
        "backend/research/priority2r_xqrs_integration/report.py",
        "backend/research/priority2r_xqrs_integration/study.py",
        "backend/research/results/priority2r/xqrs-integration/xqrs-candidate-input-contract.json",
        "backend/research/results/priority2r/xqrs-integration/xqrs-candidate-registry.json",
    )
    candidate_hashes = {path: sha256_file(ROOT / path) for path in protected_candidate_paths}
    for path, value in candidate_hashes.items():
        assert value == expected[path], f"Scientific candidate identity drift: {path}"
    assert len(manifest["records"]) == 75 and manifest["intended_record_leads"] == 900
    dataset_hashes = {
        row["file"]: row["sha256"] for row in manifest["files"]
        if row.get("file") and row.get("sha256")
    }
    assert len(dataset_hashes) == 229
    for filename, expected_hash in dataset_hashes.items():
        assert sha256_file(DATA / filename) == expected_hash, f"Dataset hash mismatch: {filename}"
    source_hashes = {path: sha256_file(ROOT / path) for path in SOURCE_PATHS}
    resource_hash = None
    resource_path = phase4r_output_root / "phase4r-resource-protocol.json"
    if include_resource_protocol and resource_path.is_file():
        resource_hash = sha256_file(resource_path)
    identity = {
        "candidate_id": "R2R-C03",
        "candidate_configuration_sha256": protocol["candidate"]["configuration_sha256"],
        "candidate_source_sha256_by_path": candidate_hashes,
        "evaluator_sha256": protocol["matching"]["sha256"],
        "protocol_sha256": old_freeze["protocol_sha256"],
        "dataset_manifest_sha256": old_freeze["dataset_manifest_sha256"],
        "dataset_file_sha256_by_name": dataset_hashes,
        "runner_source_sha256_by_path": source_hashes,
        "resource_protocol_sha256": resource_hash,
        "phase4r_label": "R2R-C03 / Phase4R Execution Package v2",
        "data_role": "EXPOSED ENGINEERING / DEBUG ONLY",
    }
    identity["identity_sha256"] = canonical_sha256(identity)
    return identity


def _emit_progress(callback: Callable[[dict], None] | None, **fields: object) -> None:
    if callback is not None:
        callback({"utc": datetime.now(UTC).isoformat(), **fields})


def _fingerprint_xqrs(
    algo: str,
    raw: np.ndarray,
    fs: float,
    spans: list[tuple[int, int]],
    *,
    selected_by_span: dict[int, set[int]] | None = None,
    captured_events: dict[int, dict[int, list[dict]]] | None = None,
    stage_callback: Callable[[dict], None] | None = None,
) -> tuple[dict, dict[int, dict[int, tuple[int, str]]]]:
    detections: list[int] = []
    backsearch: list[int] = []
    statuses: list[str] = []
    initialization: list[str] = []
    runtimes: list[float] = []
    errors: list[str] = []
    initial_states: list[dict] = []
    final_states: list[dict] = []
    fingerprints: dict[int, dict[int, tuple[int, str]]] = {}
    decision_count = 0
    for span_index, (start, end) in enumerate(spans):
        fingerprinter = DecisionFingerprinter()
        sequence = [0]
        selected = (selected_by_span or {}).get(span_index, set())

        def sink(
            event: dict,
            *,
            fingerprint: DecisionFingerprinter = fingerprinter,
            selected_samples: set[int] = selected,
            local_span_index: int = span_index,
            span_start: int = start,
            span_end: int = end,
            event_store: dict[int, dict[int, list[dict]]] | None = captured_events,
            event_sequence: list[int] = sequence,
        ) -> None:
            fingerprint.add(event)
            if "sample_local" not in event:
                return
            sample = int(event["sample_local"])
            if event_store is not None and sample in selected_samples:
                event_store.setdefault(local_span_index, {}).setdefault(sample, []).append({
                    **event,
                    "sample_global": span_start + sample,
                    "span_start": span_start,
                    "span_end": span_end,
                    "span_index": local_span_index,
                    "decision_sequence": event_sequence[0],
                })
            event_sequence[0] += 1

        _emit_progress(
            stage_callback, stage="before_detector", algorithm=algo,
            span_index=span_index, span_start=start, span_end=end,
        )
        result = run_xqrs(
            raw[start:end], fs, units="mV", learn=True,
            initial_state_ablation=(algo == "c03"),
            capture_decisions=False, decision_sink=sink,
        )
        if result.error_type == "MemoryError":
            raise MemoryError(result.error_message or "XQRS returned a structured MemoryError")
        _emit_progress(
            stage_callback, stage="after_detector", algorithm=algo,
            span_index=span_index, span_start=start, span_end=end,
            status=result.status, event_count=fingerprinter.event_count,
        )
        statuses.append(result.status)
        initialization.append(result.initialization)
        runtimes.append(result.runtime_seconds)
        if result.error_type:
            errors.append(f"{result.error_type}: {result.error_message}")
        initial_states.append(result.initial_state)
        final_states.append(result.final_state)
        if result.status in OK:
            detections.extend((result.fiducials + start).tolist())
            backsearch.extend(start + int(sample) for sample in result.backsearch_fiducials)
        fingerprints[span_index] = fingerprinter.fingerprints()
        decision_count += fingerprinter.event_count
        del result, fingerprinter
    overall = (
        "success_zero_detections" if not detections else "success"
    ) if all(status in OK for status in statuses) else "unavailable"
    identity = (
        "xqrs_initial_state_ablation" if algo == "c03" else "wfdb_xqrs_4_3_1_default"
    )
    return {
        "algorithm_identity": identity,
        "status": overall,
        "span_statuses": statuses,
        "initialization": initialization,
        "runtime_seconds": sum(runtimes),
        "errors": errors,
        "detections": sorted(int(sample) for sample in detections),
        "backsearch": sorted(backsearch),
        "decisions": [],
        "decision_count": decision_count,
        "initial_states": initial_states,
        "final_states": final_states,
    }, fingerprints


def _science_equal(first: dict, second: dict) -> bool:
    keys = (
        "status", "span_statuses", "initialization", "detections",
        "backsearch", "initial_states", "final_states", "errors",
    )
    return all(first.get(key) == second.get(key) for key in keys)


def _append_jsonl(stream, row: dict) -> None:
    stream.write(json.dumps(
        row, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ))
    stream.write("\n")


def _contextual_progress(
    callback: Callable[[dict], None] | None, identity: dict
) -> Callable[[dict], None] | None:
    if callback is None:
        return None
    def emit(event: dict) -> None:
        callback({
            "record": identity.get("record"),
            "lead": identity.get("lead"),
            "channel": identity.get("channel"),
            **event,
        })
    return emit


def process_one_lead(
    raw: np.ndarray,
    fs: float,
    refs: np.ndarray,
    symbols: np.ndarray,
    flutter: list[tuple[int, int]],
    identity: dict,
    units: str,
    sidecar,
    *,
    stage_callback: Callable[[dict], None] | None = None,
) -> dict:
    stage_callback = _contextual_progress(stage_callback, identity)
    spans = legacy.finite_spans(raw)
    eligible_support = sum(
        any(start <= sample < end for start, end in spans)
        and not any(a <= sample < b for a, b in flutter)
        for sample in refs
    )
    if units not in {"mV", "µV", "V"}:
        return {
            "identity": identity, "status": "xqrs_units_unavailable", "units": units,
            "spans": spans, "nonfinite_samples": int((~np.isfinite(raw)).sum()),
            "reference_support": int(eligible_support), "algorithms": {}, "scores": {},
            "changed_decisions_count": 0,
            "changed_decisions_artifact": "changed-decisions.jsonl",
        }
    factor = {"mV": 1.0, "µV": 0.001, "V": 1000.0}[units]
    _emit_progress(stage_callback, stage="before_physical_to_mV", source_array_nbytes=int(raw.nbytes))
    raw_mv = raw * factor
    _emit_progress(
        stage_callback, stage="after_physical_to_mV", source_array_nbytes=int(raw.nbytes),
        detector_input_nbytes=int(raw_mv.nbytes), conversion_factor=factor,
    )
    _emit_progress(stage_callback, stage="before_current_detector")
    current = legacy.run_algorithm("current", raw_mv, fs, spans)
    _emit_progress(
        stage_callback, stage="after_current_detector", status=current.get("status"),
        detection_count=len(current.get("detections", [])),
    )
    if any(error.startswith("MemoryError:") for error in current.get("errors", [])):
        raise MemoryError("Frozen current detector reported MemoryError.")
    c03, c_fp = _fingerprint_xqrs(
        "c03", raw_mv, fs, spans, stage_callback=stage_callback
    )
    faithful, f_fp = _fingerprint_xqrs(
        "faithful", raw_mv, fs, spans, stage_callback=stage_callback
    )
    runs = {"current": current, "c03": c03, "faithful": faithful}
    _emit_progress(stage_callback, stage="before_evaluator_matching")
    scores = {
        name: legacy.scored(result, refs, symbols, fs, spans, flutter)
        for name, result in runs.items()
    }
    _emit_progress(stage_callback, stage="after_evaluator_matching")
    changed_by_span: dict[int, set[int]] = {}
    if c03["status"] in OK and faithful["status"] in OK:
        for span_index in range(len(spans)):
            local = differing_samples(
                c_fp.get(span_index, {}), f_fp.get(span_index, {})
            )
            if local:
                changed_by_span[span_index] = local
    captured_c: dict[int, dict[int, list[dict]]] = {}
    captured_f: dict[int, dict[int, list[dict]]] = {}
    if changed_by_span:
        _emit_progress(
            stage_callback, stage="before_selective_trace_replay",
            changed_samples=sum(map(len, changed_by_span.values())),
        )
        replay_c, replay_c_fp = _fingerprint_xqrs(
            "c03", raw_mv, fs, spans, selected_by_span=changed_by_span,
            captured_events=captured_c, stage_callback=stage_callback,
        )
        replay_f, replay_f_fp = _fingerprint_xqrs(
            "faithful", raw_mv, fs, spans, selected_by_span=changed_by_span,
            captured_events=captured_f, stage_callback=stage_callback,
        )
        if not _science_equal(c03, replay_c) or not _science_equal(faithful, replay_f):
            raise RuntimeError("Selective trace replay changed locked detector outputs.")
        for span_index, samples in changed_by_span.items():
            for sample in samples:
                key = (span_index, sample)
                if c_fp[span_index].get(sample) != replay_c_fp[span_index].get(sample):
                    raise RuntimeError(f"C03 decision replay mismatch at {key}.")
                if f_fp[span_index].get(sample) != replay_f_fp[span_index].get(sample):
                    raise RuntimeError(f"Faithful decision replay mismatch at {key}.")
    changed_count = 0
    if changed_by_span and c03["status"] in OK and faithful["status"] in OK:
        for row in changed_decision_rows(
            c03, faithful, scores["c03"], scores["faithful"], refs, fs, identity,
            changed_by_span, captured_c, captured_f,
            ref_period_seconds=legacy.REF_PERIOD_SECONDS,
        ):
            _append_jsonl(sidecar, {"scope": "lead", **row})
            changed_count += 1
    _emit_progress(
        stage_callback, stage="after_changed_decision_serialization",
        changed_decisions_count=changed_count,
    )
    runs["current"]["decision_count"] = len(runs["current"].get("decisions", []))
    for result in (runs["c03"], runs["faithful"]):
        result["decisions"] = []
    return {
        "identity": identity,
        "status": "scored" if all(result["status"] in OK for result in runs.values())
        else "partial_unavailable",
        "units": units,
        "conversion_to_mV": factor,
        "spans": spans,
        "nonfinite_samples": int((~np.isfinite(raw_mv)).sum()),
        "reference_support": int(eligible_support),
        "algorithms": runs,
        "scores": scores,
        "changed_decisions_artifact": "changed-decisions.jsonl",
        "changed_decisions_count": changed_count,
    }


def process_boundary_challenge(
    raw: np.ndarray,
    fs: float,
    refs: np.ndarray,
    symbols: np.ndarray,
    flutter: list[tuple[int, int]],
    selected: int | None,
    identity: dict,
    units: str,
    sidecar,
    *,
    stage_callback: Callable[[dict], None] | None = None,
) -> dict:
    stage_callback = _contextual_progress(stage_callback, identity)
    if selected is None:
        return {"status": "no_eligible_target", "identity": identity}
    if units not in {"mV", "µV", "V"}:
        return {"status": "xqrs_units_unavailable", "identity": identity,
                "selected_reference_sample": selected}
    protocol = _read_json(PROTOCOL_PATH)
    period = protocol["boundary_challenge"]["ref_period_seconds"]
    start = selected - round(0.5 * period * fs)
    end = selected + math.ceil(10 * fs) + 1
    if start < 0 or end > len(raw):
        return {"status": "predeclared_insufficient_record_context", "identity": identity,
                "selected_reference_sample": selected}
    factor = {"mV": 1.0, "µV": 0.001, "V": 1000.0}[units]
    segment = raw[start:end] * factor
    if not np.isfinite(segment).all():
        return {"status": "nonfinite_boundary_span_unavailable", "identity": identity,
                "selected_reference_sample": selected, "start": start, "end": end}
    local_indices = [i for i, sample in enumerate(refs) if start <= sample < end]
    local_refs = refs[local_indices] - start
    local_symbols = symbols[local_indices]
    local_flutter = [
        (max(0, a - start), min(end - start, b - start))
        for a, b in flutter if a < end and b > start
    ]
    spans = [(0, len(segment))]
    runs: dict[str, dict] = {}
    fingerprints: dict[str, dict[int, dict[int, tuple[int, str]]]] = {}
    for name in ("faithful", "c03"):
        runs[name], fingerprints[name] = _fingerprint_xqrs(
            name, segment, fs, spans, stage_callback=stage_callback
        )
    scores = {
        name: legacy.scored(result, local_refs, local_symbols, fs, spans, local_flutter)
        for name, result in runs.items()
    }
    target_index = next(
        (i for i, sample in enumerate(local_refs) if sample == selected - start), None
    )
    challenge = {
        "status": "scored" if all(result["status"] in OK for result in runs.values())
        else "unavailable",
        "identity": identity,
        "selected_reference_sample": selected,
        "start": start,
        "end": end,
        "ref_period_seconds": period,
        "reference_support": len(local_refs),
        "target_local_index": target_index,
        "algorithms": runs,
        "scores": scores,
        "target_matched": {
            name: target_index is not None and str(target_index) in scores[name]["matches"]
            for name in runs
        },
    }
    if challenge["status"] == "scored":
        changed_by_span = {}
        changed = differing_samples(
            fingerprints["c03"][0], fingerprints["faithful"][0]
        )
        if changed:
            changed_by_span[0] = changed
            captured: dict[str, dict[int, dict[int, list[dict]]]] = {
                "c03": {}, "faithful": {}
            }
            replay: dict[str, dict] = {}
            for name in ("c03", "faithful"):
                replay[name], replay_fp = _fingerprint_xqrs(
                    name, segment, fs, spans, selected_by_span=changed_by_span,
                    captured_events=captured[name], stage_callback=stage_callback,
                )
                if not _science_equal(runs[name], replay[name]):
                    raise RuntimeError(f"Boundary {name} selective trace replay drift.")
                for sample in changed:
                    if replay_fp[0].get(sample) != fingerprints[name][0].get(sample):
                        raise RuntimeError(f"Boundary {name} event fingerprint drift at {sample}.")
            changed_count = 0
            for changed_count, row in enumerate(changed_decision_rows(
                runs["c03"], runs["faithful"], scores["c03"], scores["faithful"],
                local_refs, fs, identity, changed_by_span,
                captured["c03"], captured["faithful"],
                ref_period_seconds=legacy.REF_PERIOD_SECONDS,
            ), start=1):
                _append_jsonl(sidecar, {"scope": "boundary", **row})
        else:
            changed_count = 0
        challenge["changed_decisions_artifact"] = "changed-decisions.jsonl"
        challenge["changed_decisions_count"] = changed_count
    for result in runs.values():
        result["decisions"] = []
    return challenge


def write_record_stage(
    record: str,
    metadata: dict,
    stage_path: Path,
    identity: dict,
    *,
    fault_at: str | None = None,
    progress_callback: Callable[[dict], None] | None = None,
) -> dict:
    """Write a complete record into a private staging directory."""
    if stage_path.exists():
        unexpected = {
            child.name for child in stage_path.iterdir()
            if child.name != "worker-input.json"
        }
        if unexpected:
            raise FileExistsError(
                f"Record staging directory contains unexpected files: {sorted(unexpected)}"
            )
    stage_path.mkdir(parents=True, exist_ok=True)
    progress_path = stage_path / "progress.json"

    def progress(event: dict) -> None:
        if progress_callback is not None:
            progress_callback(event)
        atomic_write_json(progress_path, event)

    progress({"record": record, "stage": "before_signal_load", "utc": datetime.now(UTC).isoformat()})
    signal = wfdb.rdrecord(str(DATA / record), physical=True)
    progress({
        "record": record, "stage": "after_signal_load", "signal_shape": list(signal.p_signal.shape),
        "signal_dtype": str(signal.p_signal.dtype), "signal_nbytes": int(signal.p_signal.nbytes),
        "lead_count": int(signal.n_sig), "samples": int(signal.sig_len), "fs": float(signal.fs),
    })
    ann = wfdb.rdann(str(DATA / record), "atr")
    assert signal.fs == metadata["fs"] and signal.sig_len == metadata["samples"]
    refs, symbols, flutter = evaluation.references(ann, signal.sig_len)
    excluded = Counter(symbol for symbol in ann.symbol if symbol not in evaluation.BEAT_SYMBOLS)
    first_allowed = math.ceil(60 * signal.fs)
    last_allowed = signal.sig_len - 1 - math.ceil(10 * signal.fs)
    selected = next(
        (int(sample) for sample in refs if first_allowed <= sample <= last_allowed
         and not any(a <= sample < b for a, b in flutter)),
        None,
    )
    leads: list[dict] = []
    boundaries: list[dict] = []
    record_json_path = stage_path / "record.json"
    sidecar_path = stage_path / "changed-decisions.jsonl"
    start_time = time.perf_counter()
    with sidecar_path.open("x", encoding="utf-8", newline="\n") as sidecar:
        for channel in range(signal.n_sig):
            lead = signal.sig_name[channel]
            row_identity = {
                "patient_id": metadata["patient_id"], "record": record,
                "channel": channel, "lead": lead, "fs": signal.fs,
                "adc_gain_per_mV": metadata["adc_gain_per_mV"][channel],
                "digital_baseline": metadata["baseline"][channel],
            }
            progress({"record": record, "lead": lead, "channel": channel,
                      "stage": "before_lead", "utc": datetime.now(UTC).isoformat()})
            row = process_one_lead(
                signal.p_signal[:, channel], signal.fs, refs, symbols, flutter,
                row_identity, signal.units[channel], sidecar, stage_callback=progress,
            )
            leads.append(row)
            boundary = process_boundary_challenge(
                signal.p_signal[:, channel], signal.fs, refs, symbols, flutter,
                selected, row_identity, signal.units[channel], sidecar,
                stage_callback=progress,
            )
            boundaries.append(boundary)
            progress({"record": record, "lead": lead, "channel": channel,
                      "stage": "after_lead", "utc": datetime.now(UTC).isoformat(),
                      "changed_decisions_count": row.get("changed_decisions_count", 0)})
            if fault_at == "after_first_lead" and channel == 0:
                raise MemoryError("Injected Phase4R test-only MemoryError after first lead.")
        sidecar.flush()
        os.fsync(sidecar.fileno())
    output = {
        "schema": "phase4r-record-v2",
        "data_role": "EXPOSED ENGINEERING / DEBUG ONLY",
        "record": record,
        "patient_id": metadata["patient_id"],
        "annotation_count": len(ann.sample),
        "included_reference_count": len(refs),
        "excluded_symbols": dict(excluded),
        "references": refs.tolist(),
        "symbols": symbols.tolist(),
        "flutter": flutter,
        "leads": leads,
        "boundary_selected_reference_sample": selected,
        "boundary": boundaries,
    }
    with record_json_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(output, stream, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    progress({
        "record": record, "stage": "after_record_persistence",
        "record_json_bytes": record_json_path.stat().st_size,
        "changed_decisions_bytes": sidecar_path.stat().st_size,
    })
    del signal, ann, refs, symbols, flutter, leads, boundaries, output
    progress({"record": record, "stage": "after_explicit_object_release"})
    try:
        progress_path.unlink()
    except FileNotFoundError:
        pass
    record_hash = sha256_file(record_json_path)
    sidecar_hash = sha256_file(sidecar_path)
    with sidecar_path.open(encoding="utf-8") as stream:
        changed_count = sum(1 for _ in stream)
    completion = {
        "status": "complete",
        "record": record,
        "identity_sha256": identity["identity_sha256"],
        "record_json_sha256": record_hash,
        "changed_decisions_sha256": sidecar_hash,
        "changed_decision_rows": changed_count,
        "elapsed_seconds": time.perf_counter() - start_time,
        "completed_utc": datetime.now(UTC).isoformat(),
    }
    atomic_write_json(stage_path / "complete.json", completion)
    progress({"record": record, "stage": "after_worker_completion"})
    try:
        progress_path.unlink()
    except FileNotFoundError:
        pass
    return completion


def verify_complete_record(path: Path, identity_sha256: str) -> tuple[bool, str]:
    marker_path = path / "complete.json"
    record_path = path / "record.json"
    sidecar_path = path / "changed-decisions.jsonl"
    try:
        marker = _read_json(marker_path)
        if marker.get("status") != "complete" or marker.get("identity_sha256") != identity_sha256:
            return False, "completion identity mismatch"
        if sha256_file(record_path) != marker["record_json_sha256"]:
            return False, "record output hash mismatch"
        if sha256_file(sidecar_path) != marker["changed_decisions_sha256"]:
            return False, "changed-decision artifact hash mismatch"
        return True, "verified"
    except (OSError, KeyError, ValueError, json.JSONDecodeError):
        return False, "missing or malformed completion artifact"


def _system_memory() -> dict[str, int]:
    if os.name == "nt":
        kernel32, _ = _windows_memory_api()
        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(status)
        kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return {
            "total_bytes": int(status.ullTotalPhys),
            "available_bytes": int(status.ullAvailPhys),
            "load_percent": int(status.dwMemoryLoad),
        }
    try:
        import psutil  # type: ignore[import-not-found]
        state = psutil.virtual_memory()
        return {"total_bytes": int(state.total), "available_bytes": int(state.available),
                "load_percent": int(state.percent)}
    except ImportError:
        page_size = os.sysconf("SC_PAGE_SIZE")
        return {
            "total_bytes": page_size * os.sysconf("SC_PHYS_PAGES"),
            "available_bytes": page_size * os.sysconf("SC_AVPHYS_PAGES"),
            "load_percent": 0,
        }


def validate_resource_protocol(
    resource_protocol: dict, *, available_memory_bytes: int | None = None
) -> dict:
    """Apply the sealed memory budget and hard worker-count contract."""
    required = {
        "stop_if_available_system_memory_below_bytes",
        "minimum_start_available_system_memory_bytes",
        "measured_worker_peak_rss_bytes",
        "worker_peak_budget_bytes",
        "parent_reserve_bytes",
        "max_active_record_workers",
        "memory_sample_interval_seconds",
    }
    missing = required - resource_protocol.keys()
    if missing:
        raise ValueError(f"Resource protocol is missing fields: {sorted(missing)}")
    if resource_protocol["max_active_record_workers"] != MAX_ACTIVE_RECORD_WORKERS:
        raise ValueError("Resource protocol worker count differs from the hard runner bound.")
    if resource_protocol["memory_sample_interval_seconds"] != 0.5:
        raise ValueError("Resource protocol sampling interval differs from runner implementation.")
    memory = _system_memory()
    available = (
        memory["available_bytes"] if available_memory_bytes is None
        else int(available_memory_bytes)
    )
    stop_floor = int(resource_protocol["stop_if_available_system_memory_below_bytes"])
    minimum_start = int(resource_protocol["minimum_start_available_system_memory_bytes"])
    worker_budget = int(resource_protocol["worker_peak_budget_bytes"])
    parent_reserve = int(resource_protocol["parent_reserve_bytes"])
    if min(stop_floor, minimum_start, worker_budget, parent_reserve) < 0:
        raise ValueError("Resource protocol memory limits must be nonnegative.")
    if minimum_start <= stop_floor or worker_budget == 0:
        raise ValueError("Resource protocol has inconsistent start, stop, or worker limits.")
    safe_workers = max(
        0, (available - stop_floor - parent_reserve) // worker_budget
    )
    selected_workers = min(MAX_ACTIVE_RECORD_WORKERS, safe_workers)
    result = {
        "total_system_memory_bytes": memory["total_bytes"],
        "available_system_memory_bytes": available,
        "stop_floor_bytes": stop_floor,
        "minimum_start_bytes": minimum_start,
        "measured_worker_peak_rss_bytes": int(
            resource_protocol["measured_worker_peak_rss_bytes"]
        ),
        "worker_peak_budget_bytes": worker_budget,
        "parent_reserve_bytes": parent_reserve,
        "safe_workers_by_memory_formula": safe_workers,
        "hard_max_active_workers": MAX_ACTIVE_RECORD_WORKERS,
        "selected_workers": selected_workers,
        "formula": "floor(max(0, available_system_bytes - stop_floor_bytes - parent_reserve_bytes) / worker_peak_budget_bytes)",
    }
    if available < minimum_start or selected_workers < 1:
        raise RuntimeError(
            "Current system memory is below the sealed Phase4R start budget: "
            f"available={available}, minimum_start={minimum_start}, "
            f"memory_safe_workers={safe_workers}."
        )
    return result


def verify_resource_identity_contract(
    resource_protocol: dict,
    identity: dict,
    baseline_identity: dict,
    source_manifest: dict,
) -> None:
    """Reject a resource policy sealed against different science or runner bytes."""
    locked = resource_protocol.get("code_and_science_identity", {})
    comparisons = {
        "baseline_identity_without_resource_protocol_sha256": baseline_identity.get(
            "identity_sha256"
        ),
        "runner_source_sha256_by_path": identity.get("runner_source_sha256_by_path"),
        "candidate_configuration_sha256": identity.get("candidate_configuration_sha256"),
        "evaluator_sha256": identity.get("evaluator_sha256"),
        "protocol_sha256": identity.get("protocol_sha256"),
        "dataset_manifest_sha256": identity.get("dataset_manifest_sha256"),
    }
    for key, actual in comparisons.items():
        if locked.get(key) != actual:
            raise ValueError(f"Resource protocol identity mismatch for {key}.")
    manifest_sha = source_manifest.get("manifest_sha256")
    unsigned_manifest = {
        key: value for key, value in source_manifest.items() if key != "manifest_sha256"
    }
    if manifest_sha != canonical_sha256(unsigned_manifest):
        raise ValueError("Runner source manifest canonical hash is invalid.")
    if locked.get("runner_source_manifest_sha256") != manifest_sha:
        raise ValueError("Resource protocol references a different runner source manifest.")
    if source_manifest.get("source_sha256_by_path") != identity.get(
        "runner_source_sha256_by_path"
    ):
        raise ValueError("Runner source manifest does not match the active source files.")


def _process_memory(pid: int) -> tuple[int | None, int | None]:
    if os.name != "nt":
        try:
            import psutil  # type: ignore[import-not-found]
            info = psutil.Process(pid).memory_info()
            return int(info.rss), int(info.vms)
        except (ImportError, OSError):
            return None, None
    kernel32, psapi = _windows_memory_api()
    handle = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
    if not handle:
        return None, None
    try:
        counters = _ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        ok = psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        return (
            int(counters.WorkingSetSize) if ok else None,
            int(counters.PagefileUsage) if ok else None,
        )
    finally:
        kernel32.CloseHandle(handle)


def _windows_memory_api() -> tuple[object, object]:
    """Lazily bind Windows memory APIs once and reuse stable ctypes signatures."""
    global _WINDOWS_MEMORY_API
    if os.name != "nt":
        raise OSError("Windows memory APIs are unavailable on this platform.")
    if _WINDOWS_MEMORY_API is None:
        with _WINDOWS_MEMORY_API_LOCK:
            if _WINDOWS_MEMORY_API is None:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                psapi = ctypes.WinDLL("psapi", use_last_error=True)
                kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
                kernel32.OpenProcess.restype = wintypes.HANDLE
                kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
                kernel32.CloseHandle.restype = wintypes.BOOL
                kernel32.GetCurrentProcess.argtypes = []
                kernel32.GetCurrentProcess.restype = wintypes.HANDLE
                kernel32.GetProcessHandleCount.argtypes = [
                    wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)
                ]
                kernel32.GetProcessHandleCount.restype = wintypes.BOOL
                kernel32.GlobalMemoryStatusEx.argtypes = [_MEMORY_STATUS_EX_POINTER]
                kernel32.GlobalMemoryStatusEx.restype = wintypes.BOOL
                psapi.GetProcessMemoryInfo.argtypes = [
                    wintypes.HANDLE, _PROCESS_MEMORY_COUNTERS_POINTER, wintypes.DWORD
                ]
                psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
                _WINDOWS_MEMORY_API = (kernel32, psapi)
    return _WINDOWS_MEMORY_API


def _process_handle_count(pid: int | None = None) -> int | None:
    """Return a process handle count without retaining an extra OS handle."""
    if os.name != "nt":
        return None
    kernel32, _ = _windows_memory_api()
    process_id = os.getpid() if pid is None else int(pid)
    if process_id == os.getpid():
        handle = kernel32.GetCurrentProcess()
        close_handle = False
    else:
        handle = kernel32.OpenProcess(0x0400 | 0x0010, False, process_id)
        close_handle = True
    if not handle:
        return None
    try:
        count = wintypes.DWORD()
        return int(count.value) if kernel32.GetProcessHandleCount(
            handle, ctypes.byref(count)
        ) else None
    finally:
        if close_handle:
            kernel32.CloseHandle(handle)


def _parent_thread_count() -> int:
    """Count active Python threads in the long-lived runner parent."""
    return threading.active_count()


def _append_memory_row(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=MEMORY_CSV_FIELDS, extrasaction="raise")
        if not exists:
            writer.writeheader()
        writer.writerow({field: row.get(field) for field in MEMORY_CSV_FIELDS})
        stream.flush()
        os.fsync(stream.fileno())


def _append_parent_resource_boundary(
    path: Path,
    *,
    run_id: str,
    record: str,
    stage: str,
    started: float,
    worker_pid: int | None = None,
    active_workers: int = 0,
) -> None:
    """Persist a parent RSS/handle/thread snapshot at a record lifecycle boundary."""
    parent_pid = os.getpid()
    parent_rss, parent_vms = _process_memory(parent_pid)
    memory = _system_memory()
    _append_memory_row(path, {
        "run_id": run_id,
        "sample_kind": "lifecycle",
        "record": record,
        "utc_epoch_seconds": time.time(),
        "elapsed_seconds": time.time() - started,
        "parent_pid": parent_pid,
        "worker_pid": worker_pid,
        "parent_rss_bytes": parent_rss,
        "parent_vms_bytes": parent_vms,
        "worker_rss_bytes": None,
        "worker_vms_bytes": None,
        "aggregate_rss_bytes": parent_rss,
        "available_system_bytes": memory["available_bytes"],
        "total_system_bytes": memory["total_bytes"],
        "active_workers": active_workers,
        "stage": stage,
        "parent_handle_count": _process_handle_count(),
        "parent_thread_count": _parent_thread_count(),
    })


def launch_worker(
    command: list[str],
    *,
    record: str,
    stage_dir: Path,
    log_path: Path,
    memory_csv: Path,
    run_id: str = "unassigned",
    memory_floor_bytes: int | None = None,
) -> dict:
    """Run one record worker, sampling memory and returning its actual exit status."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    _append_parent_resource_boundary(
        memory_csv, run_id=run_id, record=record, stage="before_child",
        started=started,
    )
    log = log_path.open("w", encoding="utf-8", newline="\n")
    proc = subprocess.Popen(
        command, cwd=ROOT / "backend", stdout=log,
        stderr=subprocess.STDOUT, text=True,
    )
    peak_worker = 0
    peak_parent = 0
    peak_aggregate = 0
    min_available = None
    latest_progress = {}
    monitor_error = None
    try:
        while proc.poll() is None:
            time.sleep(0.5)
            parent_rss, parent_vms = _process_memory(os.getpid())
            worker_rss, worker_vms = _process_memory(proc.pid)
            memory = _system_memory()
            peak_worker = max(peak_worker, worker_rss or 0)
            peak_parent = max(peak_parent, parent_rss or 0)
            peak_aggregate = max(peak_aggregate, (worker_rss or 0) + (parent_rss or 0))
            min_available = memory["available_bytes"] if min_available is None else min(
                min_available, memory["available_bytes"]
            )
            _append_memory_row(memory_csv, {
                "run_id": run_id,
                "sample_kind": "periodic",
                "record": record,
                "utc_epoch_seconds": time.time(),
                "elapsed_seconds": time.time() - started,
                "parent_pid": os.getpid(),
                "worker_pid": proc.pid,
                "parent_rss_bytes": parent_rss,
                "parent_vms_bytes": parent_vms,
                "worker_rss_bytes": worker_rss,
                "worker_vms_bytes": worker_vms,
                "aggregate_rss_bytes": (worker_rss or 0) + (parent_rss or 0),
                "available_system_bytes": memory["available_bytes"],
                "total_system_bytes": memory["total_bytes"],
                "active_workers": 1,
                "lead": latest_progress.get("lead"),
                "algorithm": latest_progress.get("algorithm"),
                "stage": latest_progress.get("stage"),
                "signal_nbytes": latest_progress.get("signal_nbytes"),
                "detector_input_nbytes": latest_progress.get("detector_input_nbytes"),
                "parent_handle_count": _process_handle_count(),
                "parent_thread_count": _parent_thread_count(),
            })
            if memory_floor_bytes is not None and memory["available_bytes"] < memory_floor_bytes:
                proc.terminate()
                proc.wait(timeout=10)
                break
    except (OSError, ValueError, RuntimeError) as exc:
        monitor_error = f"{type(exc).__name__}: {exc}"
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
        log.flush()
        os.fsync(log.fileno())
        log.close()
    exit_code = proc.wait()
    _append_parent_resource_boundary(
        memory_csv, run_id=run_id, record=record, stage="after_child_exit",
        started=started, worker_pid=proc.pid,
    )
    progress_path = stage_dir / "progress.json"
    if progress_path.exists():
        try:
            latest_progress = _read_json(progress_path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            monitor_error = monitor_error or f"final progress read failed: {type(exc).__name__}: {exc}"
    elif (stage_dir / "complete.json").is_file():
        latest_progress = {"record": record, "stage": "after_worker_completion"}
    return {
        "worker_pid": proc.pid,
        "exit_code": exit_code,
        "peak_worker_rss_bytes": peak_worker or None,
        "peak_parent_rss_bytes": peak_parent or None,
        "peak_aggregate_rss_bytes": peak_aggregate or None,
        "minimum_available_system_bytes": min_available,
        "elapsed_seconds": time.time() - started,
        "last_progress": latest_progress,
        "monitor_error": monitor_error,
        "terminated_for_resource_floor": bool(
            memory_floor_bytes is not None and min_available is not None
            and min_available < memory_floor_bytes
        ),
    }


def update_run_status(path: Path, records: dict[str, dict]) -> None:
    atomic_write_json(path, {
        "schema": "phase4r-run-status-v1",
        "updated_utc": datetime.now(UTC).isoformat(),
        "data_role": "EXPOSED ENGINEERING / DEBUG ONLY",
        "records": records,
    })


def quarantine_failed_stage(stage_dir: Path, quarantine_dir: Path, record: str) -> Path:
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    target = quarantine_dir / f"{record}-failed-{uuid.uuid4().hex}"
    if stage_dir.exists():
        os.replace(stage_dir, target)
    return target


def run_records(
    records: list[str],
    run_dir: Path,
    *,
    resource_protocol: dict | None = None,
    phase4r_output_root: Path = PHASE4R_OUT,
) -> dict:
    """Run records serially, in one-record subprocesses, with resumable commits."""
    resource_path = phase4r_output_root / "phase4r-resource-protocol.json"
    if resource_protocol is not None:
        if not resource_path.is_file():
            raise ValueError("Resource protocol must be sealed before it is supplied to the runner.")
        if _read_json(resource_path) != resource_protocol:
            raise ValueError("Supplied resource protocol differs from its sealed file.")
        resource_preflight = validate_resource_protocol(resource_protocol)
    else:
        resource_preflight = None
    identity = build_execution_identity(
        include_resource_protocol=resource_protocol is not None,
        phase4r_output_root=phase4r_output_root,
    )
    if resource_protocol is not None:
        baseline_identity = build_execution_identity(
            include_resource_protocol=False,
            phase4r_output_root=phase4r_output_root,
        )
        source_manifest = _read_json(
            phase4r_output_root / "phase4r-runner-source-hashes.json"
        )
        verify_resource_identity_contract(
            resource_protocol, identity, baseline_identity, source_manifest
        )
    run_dir.mkdir(parents=True, exist_ok=True)
    record_root = run_dir / "records"
    staging = run_dir / "staging"
    quarantine = run_dir / "quarantine"
    logs = run_dir / "logs"
    for directory in (record_root, staging, quarantine, logs):
        directory.mkdir(parents=True, exist_ok=True)
    identity_path = run_dir / "execution-identity.json"
    run_id = hashlib.sha256(
        f"{run_dir.resolve()}\0{identity['identity_sha256']}".encode()
    ).hexdigest()[:20]
    if identity_path.exists():
        existing = _read_json(identity_path)
        if existing.get("identity_sha256") != identity["identity_sha256"]:
            raise ValueError("Cannot resume Phase4R run under changed execution identity.")
    else:
        atomic_write_json(identity_path, identity)
    status_path = run_dir / "status.json"
    if resource_preflight is not None:
        atomic_write_json(run_dir / "resource-preflight.json", resource_preflight)
    status_data = _read_json(status_path).get("records", {}) if status_path.exists() else {}
    metadata = {row["record"]: row for row in _read_json(MANIFEST_PATH)["records"]}
    memory_csv = phase4r_output_root / "phase4r-worker-memory.csv"
    memory_floor = (
        int(resource_protocol["stop_if_available_system_memory_below_bytes"])
        if resource_protocol is not None else None
    )
    for record in records:
        if record not in metadata:
            raise ValueError(f"Unknown predeclared INCART record: {record}")
        target = record_root / record
        valid, reason = verify_complete_record(target, identity["identity_sha256"])
        if valid:
            status_data[record] = {"status": "complete", "resume": "verified_complete_hash"}
            update_run_status(status_path, status_data)
            continue
        if target.exists():
            invalid_target = quarantine / f"{record}-invalid-{uuid.uuid4().hex}"
            os.replace(target, invalid_target)
            status_data[record] = {"status": "invalidated", "reason": reason,
                                   "quarantined_path": str(invalid_target)}
        record_started = time.time()
        stage_dir = staging / f"{record}-{uuid.uuid4().hex}"
        stage_dir.mkdir()
        status_data[record] = {
            "status": "in_progress", "identity_sha256": identity["identity_sha256"],
            "started_utc": datetime.now(UTC).isoformat(), "previous_validation": reason,
        }
        update_run_status(status_path, status_data)
        atomic_write_json(stage_dir / "worker-input.json", {
            "record": record, "metadata": metadata[record], "identity": identity,
            "run_id": run_id,
        })
        command = [
            sys.executable, "-m", "research.priority2r_phase4r.worker",
            "--record", record, "--stage-dir", str(stage_dir),
        ]
        outcome = launch_worker(
            command, record=record, stage_dir=stage_dir,
            log_path=logs / f"{record}.log", memory_csv=memory_csv,
            run_id=run_id,
            memory_floor_bytes=memory_floor,
        )
        if outcome.get("monitor_error") and outcome["exit_code"] == 0:
            outcome["exit_code"] = 70
            outcome["failure_reason"] = (
                "Worker monitor failed; the record cannot pass resource validation."
            )
        stage_memory_path = stage_dir / "worker-stage-memory.csv"
        if stage_memory_path.is_file():
            with stage_memory_path.open(encoding="utf-8", newline="") as stream:
                stage_rows = list(csv.DictReader(stream))
            worker_rss = [int(row["worker_rss_bytes"]) for row in stage_rows
                          if row.get("worker_rss_bytes")]
            parent_rss = [int(row["parent_rss_bytes"]) for row in stage_rows
                          if row.get("parent_rss_bytes")]
            aggregate_rss = [int(row["aggregate_rss_bytes"]) for row in stage_rows
                             if row.get("aggregate_rss_bytes")]
            available = [int(row["available_system_bytes"]) for row in stage_rows
                         if row.get("available_system_bytes")]
            outcome["parent_sampled_worker_rss_peak_bytes"] = outcome.get(
                "peak_worker_rss_bytes"
            )
            if worker_rss:
                outcome["peak_worker_rss_bytes"] = max(worker_rss)
            if parent_rss:
                outcome["peak_parent_rss_bytes"] = max(
                    parent_rss + [outcome.get("peak_parent_rss_bytes") or 0]
                )
            if aggregate_rss:
                outcome["peak_aggregate_rss_bytes"] = max(aggregate_rss)
            if available:
                outcome["minimum_available_system_bytes"] = min(
                    available + [outcome.get("minimum_available_system_bytes") or min(available)]
                )
            outcome["worker_memory_sample_count"] = len(stage_rows)
            outcome["worker_memory_measurement"] = (
                "in-worker 0.5-second RSS/VMS sampling plus lifecycle-stage snapshots"
            )
            for row in stage_rows:
                _append_memory_row(memory_csv, row)
            if outcome["exit_code"] == 0:
                stage_memory_path.unlink()
        if outcome["exit_code"] == 0 and not outcome["terminated_for_resource_floor"]:
            valid, reason = verify_complete_record(stage_dir, identity["identity_sha256"])
            if not valid:
                outcome["exit_code"] = 70
                outcome["failure_reason"] = f"worker output failed commit verification: {reason}"
        if outcome["exit_code"] == 0:
            stage_input = stage_dir / "worker-input.json"
            if stage_input.exists():
                stage_input.unlink()
            os.replace(stage_dir, target)
            status_data[record] = {
                "status": "complete", "identity_sha256": identity["identity_sha256"],
                "completed_utc": datetime.now(UTC).isoformat(),
                **outcome,
                "record_json_sha256": sha256_file(target / "record.json"),
                "changed_decisions_sha256": sha256_file(target / "changed-decisions.jsonl"),
            }
        else:
            failed = quarantine_failed_stage(stage_dir, quarantine, record)
            status_data[record] = {
                "status": "failed", "identity_sha256": identity["identity_sha256"],
                "failed_utc": datetime.now(UTC).isoformat(), "quarantined_path": str(failed),
                **outcome,
            }
        update_run_status(status_path, status_data)
        _append_parent_resource_boundary(
            memory_csv, run_id=run_id, record=record,
            stage="after_record_cleanup", started=record_started,
        )
        if status_data[record]["status"] != "complete":
            return {
                "status": "failed", "failed_record": record,
                "identity_sha256": identity["identity_sha256"], "outcome": outcome,
                "run_dir": str(run_dir),
            }
    return {
        "status": "complete" if all(
            status_data.get(record, {}).get("status") == "complete" for record in records
        ) else "incomplete",
        "records_requested": len(records),
        "records_complete": sum(
            status_data.get(record, {}).get("status") == "complete" for record in records
        ),
        "record_leads_expected": len(records) * 12,
        "identity_sha256": identity["identity_sha256"],
        "run_dir": str(run_dir),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", nargs="*", default=RECORDS)
    parser.add_argument(
        "--run-dir", type=Path,
        default=PHASE4R_OUT / "incart-technical-run",
    )
    parser.add_argument("--resource-protocol", type=Path)
    parser.add_argument("--phase4r-output-root", type=Path, default=PHASE4R_OUT)
    args = parser.parse_args()
    resource = _read_json(args.resource_protocol) if args.resource_protocol else None
    result = run_records(
        args.records, args.run_dir, resource_protocol=resource,
        phase4r_output_root=args.phase4r_output_root,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    if result["status"] != "complete":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
