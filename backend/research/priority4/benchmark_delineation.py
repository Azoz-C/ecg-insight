"""Repeated cold-cache latency and working-set benchmark on a QTDB ECG region."""

from __future__ import annotations

import argparse
import ctypes
import gc
import hashlib
import json
import os
import statistics
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import wfdb

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "research" / "priority4"))

from app.models import ConfirmedImport, ProcessingConfig
from app.processing.delineation import _CACHE, _CACHE_LOCK, delineate_region
from app.processing.validity import source_validity
from evaluate_qtdb import _qualified_inputs, parse_q1c

DATA_DIR = ROOT / "backend" / "research" / "datasets" / "priority4_qtdb_1.0.0"
METHODS = ("dwt", "dwt_cwt_onset", "dwt_prominence_guarded")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def working_set_bytes() -> int:
    if os.name == "nt":
        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(Counters),
            ctypes.c_ulong,
        ]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        process = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(counters.WorkingSetSize)
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak * (1024 if peak < 10**9 else 1))


def prepare(record_name: str, channel: int):
    record = wfdb.rdrecord(str(DATA_DIR / record_name), physical=True)
    annotation = wfdb.rdann(str(DATA_DIR / record_name), "q1c")
    references, malformed = parse_q1c(annotation, channel)
    if not references:
        raise ValueError(f"No q1c QRS references on {record_name} channel {channel}")
    if malformed:
        raise ValueError(f"Malformed q1c boundaries in {record_name}: {malformed}")
    if channel < 0 or channel >= record.p_signal.shape[1]:
        raise ValueError(f"Channel {channel} is absent from {record_name}")

    fs = float(record.fs)
    lead = str(record.sig_name[channel]) if record.sig_name else f"channel_{channel}"
    raw = np.asarray(record.p_signal[:, channel], dtype=float)
    validity, spans, beats, arrays = _qualified_inputs(raw, fs, lead, ProcessingConfig())
    analysis = SimpleNamespace(
        summary=SimpleNamespace(
            sampling_rate=fs,
            duration=(len(raw) - 1) / fs,
            samples=len(raw),
        ),
        data_validity=validity,
        qualified=SimpleNamespace(spans=spans, beats=beats),
        revision=f"benchmark:{record_name}:{channel}:{fs}",
        import_configuration=ConfirmedImport(
            source_validity=source_validity(raw, channel=lead),
            selected_signal_column=lead,
            selected_time_column=None,
            sampling_rate=fs,
            sampling_rate_source="file_metadata",
            signal_units=(record.units[channel] if record.units else "mV"),
            time_units=None,
            duration=(len(raw) - 1) / fs,
        ),
    )
    start = max(0.0, np.nextafter(min(row["qrs_onset"] for row in references) / fs, -np.inf))
    end = min(
        analysis.summary.duration,
        np.nextafter(max(row["qrs_offset"] for row in references) / fs, np.inf),
    )
    return record, references, analysis, arrays, start, end


def benchmark(record_name: str, channel: int, runs: int) -> dict:
    record, references, analysis, arrays, start, end = prepare(record_name, channel)
    measurements = {method: [] for method in METHODS}
    encoded_bytes = {method: [] for method in METHODS}
    peak_working_set = {method: [] for method in METHODS}
    deltas = {method: [] for method in METHODS}
    baseline_rss = working_set_bytes()

    for run in range(runs):
        shift = run % len(METHODS)
        order = METHODS[shift:] + METHODS[:shift]
        for method in order:
            gc.collect()
            with _CACHE_LOCK:
                _CACHE.clear()
            rss_before = working_set_bytes()
            peak = [rss_before]
            stopped = threading.Event()

            def sample_memory():
                while not stopped.is_set():
                    try:
                        peak[0] = max(peak[0], working_set_bytes())
                    except OSError:
                        pass
                    stopped.wait(0.01)

            monitor = threading.Thread(target=sample_memory, daemon=True)
            monitor.start()
            began = time.perf_counter()
            result = delineate_region(
                record_name,
                analysis,
                arrays,
                start,
                end,
                method=method,
            )
            elapsed_ms = (time.perf_counter() - began) * 1000
            stopped.set()
            monitor.join()
            encoded = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
            measurements[method].append(elapsed_ms)
            encoded_bytes[method].append(len(encoded))
            peak_working_set[method].append(peak[0])
            deltas[method].append(max(0, peak[0] - rss_before))

    summary = {}
    for method in METHODS:
        times = measurements[method]
        p95_index = max(0, int(np.ceil(0.95 * len(times))) - 1)
        summary[method] = {
            "runs": len(times),
            "latency_ms": {
                "median": float(statistics.median(times)),
                "p95_nearest_rank": float(sorted(times)[p95_index]),
                "all_runs": [float(value) for value in times],
            },
            "working_set_mb": {
                "median_peak": float(statistics.median(peak_working_set[method]) / 1_000_000),
                "p95_peak": float(sorted(peak_working_set[method])[p95_index] / 1_000_000),
                "median_delta_from_call_start": float(statistics.median(deltas[method]) / 1_000_000),
                "all_peak_mb": [float(value / 1_000_000) for value in peak_working_set[method]],
            },
            "serialized_response_bytes": {
                "median": int(statistics.median(encoded_bytes[method])),
                "max": int(max(encoded_bytes[method])),
            },
        }

    return {
        "record": record_name,
        "channel_index": channel,
        "lead": record.sig_name[channel] if record.sig_name else f"channel_{channel}",
        "sampling_rate_hz": float(record.fs),
        "signal_samples": int(record.sig_len),
        "annotated_qrs_intervals": len(references),
        "region_seconds": {"start": start, "end": end, "duration": end - start},
        "cold_cache": True,
        "method_order": "rotated fixed order across repetitions",
        "process_working_set_before_benchmark_mb": baseline_rss / 1_000_000,
        "methods": summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", default="sel308")
    parser.add_argument("--channel", type=int, default=0)
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.runs < 3:
        parser.error("At least three repetitions are required")
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite benchmark evidence: {output}")
    report = {
        "benchmark": "Priority #4R final cold-cache delineation latency",
        "method_version": "NeuroKit2 0.3.0",
        "algorithm_sha256": sha256(ROOT / "backend/app/processing/delineation.py"),
        "benchmark_source_sha256": sha256(Path(__file__)),
        "evaluation": benchmark(args.record, args.channel, args.runs),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"saved {output.relative_to(ROOT)}")
    for method, result in report["evaluation"]["methods"].items():
        print(
            f"{method}: median {result['latency_ms']['median']:.2f} ms; "
            f"p95 {result['latency_ms']['p95_nearest_rank']:.2f} ms; "
            f"median working-set peak {result['working_set_mb']['median_peak']:.1f} MB"
        )


if __name__ == "__main__":
    main()
