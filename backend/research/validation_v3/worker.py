"""One-record Phase 4R child process; exits after one record to release native memory."""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
import traceback
from pathlib import Path

from research.validation_v3.runner import (
    _append_memory_row,
    _process_memory,
    _system_memory,
    atomic_write_json,
    write_record_stage,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True)
    parser.add_argument("--stage-dir", type=Path, required=True)
    args = parser.parse_args()
    stage_dir = args.stage_dir
    input_path = stage_dir / "worker-input.json"
    inputs = json.loads(input_path.read_text(encoding="utf-8"))
    if inputs["record"] != args.record:
        raise ValueError("Worker record does not match its staged input identity.")
    started = time.time()
    parent_pid = os.getppid()
    worker_pid = os.getpid()
    run_id = inputs.get("run_id", "unassigned")
    stage_memory_path = stage_dir / "worker-stage-memory.csv"
    samples: list[dict] = []
    samples_lock = threading.Lock()
    stop_sampling = threading.Event()
    latest_event = {"record": args.record, "stage": "worker_start"}

    def sample_memory(sample_kind: str, event: dict) -> None:
        parent_rss, parent_vms = _process_memory(parent_pid)
        worker_rss, worker_vms = _process_memory(worker_pid)
        system = _system_memory()
        row = {
            "run_id": run_id,
            "sample_kind": sample_kind,
            "record": args.record,
            "utc_epoch_seconds": time.time(),
            "elapsed_seconds": time.time() - started,
            "parent_pid": parent_pid,
            "worker_pid": worker_pid,
            "parent_rss_bytes": parent_rss,
            "parent_vms_bytes": parent_vms,
            "worker_rss_bytes": worker_rss,
            "worker_vms_bytes": worker_vms,
            "aggregate_rss_bytes": (parent_rss or 0) + (worker_rss or 0),
            "available_system_bytes": system["available_bytes"],
            "total_system_bytes": system["total_bytes"],
            "active_workers": 1,
            "lead": event.get("lead"),
            "algorithm": event.get("algorithm"),
            "stage": event.get("stage"),
            "signal_nbytes": event.get("signal_nbytes", event.get("source_array_nbytes")),
            "detector_input_nbytes": event.get("detector_input_nbytes"),
        }
        with samples_lock:
            samples.append(row)

    def record_stage_memory(event: dict) -> None:
        with samples_lock:
            latest_event.update(event)
            current_event = dict(latest_event)
        sample_memory("stage", current_event)

    def sample_periodically() -> None:
        while not stop_sampling.wait(0.5):
            with samples_lock:
                current_event = dict(latest_event)
            sample_memory("worker_periodic", current_event)

    sampler = threading.Thread(
        target=sample_periodically, name="phase4r-memory-sampler", daemon=True
    )
    sampler.start()

    try:
        result = write_record_stage(
            args.record, inputs["metadata"], stage_dir, inputs["identity"],
            progress_callback=record_stage_memory, job=inputs["job"],
        )
    except BaseException as exc:
        atomic_write_json(stage_dir / "worker-failure.json", {
            "record": args.record,
            "status": "failed",
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "traceback": traceback.format_exc(),
        })
        raise
    finally:
        stop_sampling.set()
        sampler.join(timeout=3)
        if sampler.is_alive():
            raise RuntimeError("Phase4R worker memory sampler did not stop cleanly.")
        with samples_lock:
            recorded_samples = list(samples)
        for sample in recorded_samples:
            _append_memory_row(stage_memory_path, sample)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
