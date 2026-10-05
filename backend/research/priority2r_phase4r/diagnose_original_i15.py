"""Profile an exposed engineering replay using the unchanged Phase 4 runner."""

from __future__ import annotations

import csv
import ctypes
import json
import os
import threading
import time
import traceback
from ctypes import wintypes
from pathlib import Path

import numpy as np
import wfdb

from research.priority2 import evaluation
from research.priority2r_phase4 import run

ROOT = Path.cwd().parent
OUT = ROOT / "backend/research/results/priority2r/phase4r"
OUT.mkdir(parents=True, exist_ok=True)
PROFILE = OUT / "phase4r-memory-profile-original-i15-single.csv"
lock = threading.Lock()
context = {"record": "I15", "lead": "", "algorithm": "", "stage": "before_record"}
samples: list[dict] = []
stop = threading.Event()


class ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
psapi.GetProcessMemoryInfo.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD
]
kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MemoryStatus)]


def memory() -> tuple[int | None, int | None, int, int]:
    process = ProcessMemoryCounters()
    process.cb = ctypes.sizeof(process)
    ok = psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(process), process.cb
    )
    system = MemoryStatus()
    system.dwLength = ctypes.sizeof(system)
    kernel32.GlobalMemoryStatusEx(ctypes.byref(system))
    return (
        int(process.WorkingSetSize) if ok else None,
        int(process.PagefileUsage) if ok else None,
        int(system.ullAvailPhys),
        int(system.ullTotalPhys),
    )


def set_context(**values: object) -> None:
    with lock:
        context.update(values)


def snap(stage: str | None = None, **extra: object) -> None:
    rss, vms, available, total = memory()
    with lock:
        row_context = dict(context)
    samples.append({
        "utc_epoch_seconds": time.time(), "pid": os.getpid(),
        "rss_bytes": rss, "vms_bytes": vms,
        "available_system_bytes": available, "total_system_bytes": total,
        **row_context, "stage": stage or row_context["stage"], **extra,
    })


def sample_loop() -> None:
    while not stop.wait(0.4):
        snap()


def record_stage(name: str, **extra: object) -> None:
    set_context(stage=name)
    snap(name, **extra)
    rss = samples[-1]["rss_bytes"]
    print(f"{name}: rss_bytes={rss} context={context}", flush=True)


def main() -> None:
    print("Starting unchanged Phase 4 I15 engineering replay", flush=True)
    sampler = threading.Thread(target=sample_loop, daemon=True)
    sampler.start()
    start = time.time()
    failure = None
    result = None

    original_rdrecord = wfdb.rdrecord

    def rdrecord(*args: object, **kwargs: object):
        record_stage("before_signal_load")
        signal = original_rdrecord(*args, **kwargs)
        record_stage(
            "after_signal_load", signal_shape=list(signal.p_signal.shape),
            signal_dtype=str(signal.p_signal.dtype), signal_nbytes=int(signal.p_signal.nbytes),
            lead_count=int(signal.n_sig), sample_count=int(signal.sig_len), fs=float(signal.fs),
        )
        return signal

    run.wfdb.rdrecord = rdrecord
    original_rdann = wfdb.rdann

    def rdann(*args: object, **kwargs: object):
        record_stage("before_annotation_load")
        annotation = original_rdann(*args, **kwargs)
        record_stage("after_annotation_load", annotation_count=len(annotation.sample))
        return annotation

    run.wfdb.rdann = rdann
    original_one_lead = run.one_lead

    def one_lead(raw: np.ndarray, fs: float, refs: np.ndarray, symbols: np.ndarray,
                 flutter: list[tuple[int, int]], identity: dict, units: str) -> dict:
        set_context(lead=identity["lead"], algorithm="")
        record_stage("lead_started", raw_nbytes=int(raw.nbytes), unit=units)
        output = original_one_lead(raw, fs, refs, symbols, flutter, identity, units)
        record_stage(
            "lead_finished",
            output_decision_count=sum(x.get("decision_count", 0)
                                      for x in output.get("algorithms", {}).values()),
            changed_decision_count=len(output.get("changed_decisions", [])),
        )
        return output

    run.one_lead = one_lead
    original_run_algorithm = run.run_algorithm

    def run_algorithm(algo: str, raw: np.ndarray, fs: float,
                      spans: list[tuple[int, int]]) -> dict:
        set_context(algorithm=algo)
        record_stage("before_detector", signal_nbytes=int(raw.nbytes),
                     span_count=len(spans), sample_count=len(raw))
        try:
            output = original_run_algorithm(algo, raw, fs, spans)
        except BaseException as exc:
            record_stage("detector_exception", exception_type=type(exc).__name__,
                         exception=str(exc)[:400])
            raise
        record_stage("after_detector", detection_count=len(output.get("detections", [])),
                     decision_count=len(output.get("decisions", [])), status=output.get("status"))
        return output

    run.run_algorithm = run_algorithm
    original_score = evaluation.score

    def score(*args: object, **kwargs: object):
        refs, detections = np.asarray(args[0]), np.asarray(args[1])
        record_stage("before_evaluator_matching", reference_count=len(refs),
                     detection_count=len(detections))
        try:
            output = original_score(*args, **kwargs)
        except BaseException as exc:
            record_stage("evaluator_exception", exception_type=type(exc).__name__,
                         exception=str(exc)[:400])
            raise
        _metrics, matches, fp, eligible = output
        record_stage("after_evaluator_matching", match_count=len(matches), fp_count=len(fp),
                     eligible_count=len(eligible))
        return output

    run.score = score
    original_changed = run.changed_decisions

    def changed(*args: object, **kwargs: object) -> list[dict]:
        record_stage("before_changed_decision_audit",
                     c03_decisions=len(args[0].get("decisions", [])),
                     faithful_decisions=len(args[1].get("decisions", [])))
        output = original_changed(*args, **kwargs)
        record_stage("after_changed_decision_audit", changed_decision_count=len(output))
        return output

    run.changed_decisions = changed
    original_dump = run.json.dump

    def dump(*args: object, **kwargs: object):
        record_stage("before_record_serialization")
        output = original_dump(*args, **kwargs)
        record_stage("after_record_serialization")
        return output

    run.json.dump = dump

    try:
        manifest_path = ROOT / "backend/research/results/priority2r/phase4/phase4-incart-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        metadata = {item["record"]: item for item in manifest["records"]}
        run.RECORD_OUT = OUT / "debug-original-i15-single"
        run.RECORD_OUT.mkdir(exist_ok=True)
        record_stage("before_record", configured_workers=1, record="I15")
        result = run.one_record("I15", metadata["I15"])
        record_stage("after_record", record_result=result)
    except Exception as exc:  # Preserve diagnostic outcome, including MemoryError.  # noqa: BLE001
        failure = {"type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc()}
        record_stage("record_exception", exception_type=failure["type"],
                     exception=failure["message"][:400])
    finally:
        stop.set()
        sampler.join(timeout=2)
        fields = list(dict.fromkeys(key for row in samples for key in row))
        with PROFILE.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(samples)

    summary = {
        "classification": "EXPOSED ENGINEERING / DEBUG ONLY",
        "execution_source": "unchanged frozen Phase 4 one_record()",
        "record": "I15", "execution_mode": "I15 only, single process, original algorithms/order/configuration",
        "elapsed_seconds": time.time() - start, "result": result, "error": failure,
        "samples": len(samples), "profile_csv": str(PROFILE),
        "record_json": str(run.RECORD_OUT / "I15.json")
        if (run.RECORD_OUT / "I15.json").exists() else None,
        "peak_rss_bytes": max((row["rss_bytes"] or 0 for row in samples), default=None),
        "minimum_available_system_bytes": min(
            (row["available_system_bytes"] for row in samples), default=None
        ),
    }
    target = OUT / "phase4r-memory-reproduction-i15-single.json"
    target.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
