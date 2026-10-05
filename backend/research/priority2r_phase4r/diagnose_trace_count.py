"""Measure trace event volume with capture disabled and a constant-memory sink."""

from __future__ import annotations

import gc
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import wfdb

from research.priority2r_phase4 import acquire
from research.priority2r_xqrs_integration.study import run_xqrs

ROOT = Path.cwd().parent
OUT = ROOT / "backend/research/results/priority2r/phase4r"


def system_memory() -> dict[str, int]:
    import ctypes
    from ctypes import wintypes

    fields = [
        ("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]
    status_type = type("MemoryStatusEx", (ctypes.Structure,), {"_fields_": fields})
    status = status_type()
    status.dwLength = ctypes.sizeof(status)
    ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx(ctypes.byref(status))
    return {
        "total_bytes": int(status.ullTotalPhys),
        "available_bytes": int(status.ullAvailPhys),
        "load_percent": int(status.dwMemoryLoad),
    }


def main() -> None:
    print("loading I15 physical signal", flush=True)
    signal = wfdb.rdrecord(str(acquire.DATA / "I15"), physical=True)
    print(f"loaded I15 shape={signal.p_signal.shape}", flush=True)
    channel = next(i for i, name in enumerate(signal.sig_name) if name.upper() == "AVL")
    values = np.asarray(signal.p_signal[:, channel], dtype=float)
    report = {
        "classification": "EXPOSED ENGINEERING / DEBUG ONLY",
        "purpose": "Trace-volume and memory attribution; no detector-performance interpretation.",
        "record": "I15", "lead": "AVL", "channel": channel, "fs": float(signal.fs),
        "samples": len(values), "signal_nbytes": int(values.nbytes),
        "signal_dtype": str(values.dtype),
        "system_memory_before": system_memory(), "algorithms": [],
    }
    for name, ablation in (("c03", True), ("faithful", False)):
        counts: Counter[str] = Counter()
        seen = [0]

        def make_sink(algorithm: str, counter: Counter[str], event_count: list[int]):
            def callback(event: dict) -> None:
                counter[str(event.get("state_update", event.get("decision", "other")))] += 1
                event_count[0] += 1
                if event_count[0] % 100000 == 0:
                    print(f"{algorithm} streamed {event_count[0]} decision events", flush=True)
            return callback

        sink = make_sink(name, counts, seen)

        before = system_memory()
        start = time.perf_counter()
        print(f"starting {name} with trace capture disabled", flush=True)
        result = run_xqrs(
            values, signal.fs, units=signal.units[channel], learn=True,
            initial_state_ablation=ablation, capture_decisions=False, decision_sink=sink,
        )
        elapsed = time.perf_counter() - start
        print(f"finished {name}: {seen[0]} events, {result.status}", flush=True)
        report["algorithms"].append({
            "name": name,
            "status": result.status,
            "initialization": result.initialization,
            "runtime_seconds": elapsed,
            "detection_count": len(result.fiducials),
            "local_maxima": result.local_maxima,
            "streamed_event_count": sum(counts.values()),
            "event_counts": dict(counts),
            "retained_decision_count": len(result.decisions),
            "system_memory_before": before,
            "system_memory_after": system_memory(),
        })
        del result, counts
        gc.collect()
    report["system_memory_after"] = system_memory()
    (OUT / "phase4r-trace-retention-audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
