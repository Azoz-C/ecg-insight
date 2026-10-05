from __future__ import annotations

import ctypes
import json
import os
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from research.priority2r_phase4r import runner

WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="Windows ctypes sampler contract")


def test_counter_and_pointer_types_have_stable_module_identity() -> None:
    counter_type = runner._ProcessMemoryCounters
    pointer_type = runner._PROCESS_MEMORY_COUNTERS_POINTER
    status_type = runner._MemoryStatusEx
    status_pointer_type = runner._MEMORY_STATUS_EX_POINTER

    assert issubclass(counter_type, ctypes.Structure)
    assert ctypes.POINTER(counter_type) is pointer_type
    assert issubclass(status_type, ctypes.Structure)
    assert ctypes.POINTER(status_type) is status_pointer_type
    for _ in range(100):
        assert runner._ProcessMemoryCounters is counter_type
        assert runner._PROCESS_MEMORY_COUNTERS_POINTER is pointer_type
        assert runner._MemoryStatusEx is status_type
        assert runner._MEMORY_STATUS_EX_POINTER is status_pointer_type


@WINDOWS_ONLY
def test_process_memory_reuses_cached_api_signatures_and_returns_numeric_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_windll = runner.ctypes.WinDLL
    loads: list[str] = []

    def counted_windll(name: str, *, use_last_error: bool = False):
        loads.append(name)
        return real_windll(name, use_last_error=use_last_error)

    monkeypatch.setattr(runner.ctypes, "WinDLL", counted_windll)
    monkeypatch.setattr(runner, "_WINDOWS_MEMORY_API", None)
    counter_type = runner._ProcessMemoryCounters
    pointer_type = runner._PROCESS_MEMORY_COUNTERS_POINTER
    status_pointer_type = runner._MEMORY_STATUS_EX_POINTER

    with ThreadPoolExecutor(max_workers=8) as pool:
        values = list(pool.map(lambda _: runner._process_memory(os.getpid()), range(25)))
    system = runner._system_memory()
    kernel32, psapi = runner._windows_memory_api()

    assert loads == ["kernel32", "psapi"]
    assert all(
        (rss is None or isinstance(rss, int) and rss > 0)
        and (vms is None or isinstance(vms, int) and vms > 0)
        for rss, vms in values
    )
    assert runner._ProcessMemoryCounters is counter_type
    assert runner._PROCESS_MEMORY_COUNTERS_POINTER is pointer_type
    assert psapi.GetProcessMemoryInfo.argtypes[1] is pointer_type
    assert kernel32.GlobalMemoryStatusEx.argtypes[0] is status_pointer_type
    assert system["total_bytes"] > 0
    assert 0 <= system["available_bytes"] <= system["total_bytes"]
    assert 0 <= system["load_percent"] <= 100
    assert runner._WINDOWS_MEMORY_API == (kernel32, psapi)


@WINDOWS_ONLY
def test_repeated_process_samples_keep_handle_count_and_python_state_bounded() -> None:
    # Warm the lazy DLL bindings before measuring repeated-call retained state.
    assert runner._process_memory(os.getpid())[0] is not None
    handles_before = runner._process_handle_count()
    assert handles_before is not None

    tracemalloc.start()
    current_before, _ = tracemalloc.get_traced_memory()
    for _ in range(2500):
        runner._process_memory(os.getpid())
        runner._system_memory()
    current_after, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert current_after - current_before < 512 * 1024
    assert peak < 2 * 1024 * 1024
    assert runner._process_handle_count() == handles_before


@WINDOWS_ONLY
def test_parent_handle_count_helper_does_not_retain_a_handle() -> None:
    before = runner._process_handle_count()
    assert before is not None
    for _ in range(250):
        assert runner._process_handle_count() is not None
    assert runner._process_handle_count() == before


def test_memory_csv_keeps_existing_columns_and_adds_parent_resource_counts(
    tmp_path: Path,
) -> None:
    original_fields = (
        "run_id", "sample_kind", "record", "utc_epoch_seconds", "elapsed_seconds",
        "parent_pid", "worker_pid", "parent_rss_bytes", "parent_vms_bytes",
        "worker_rss_bytes", "worker_vms_bytes", "aggregate_rss_bytes",
        "available_system_bytes", "total_system_bytes", "active_workers", "lead",
        "algorithm", "stage", "signal_nbytes", "detector_input_nbytes",
    )
    assert runner.MEMORY_CSV_FIELDS[: len(original_fields)] == original_fields
    assert runner.MEMORY_CSV_FIELDS[-2:] == (
        "parent_handle_count", "parent_thread_count",
    )

    path = tmp_path / "sampler.csv"
    runner._append_memory_row(path, {
        "run_id": "utf8-test", "sample_kind": "periodic", "record": "I01",
        "parent_rss_bytes": 123, "parent_handle_count": 17,
        "parent_thread_count": 1, "stage": "after_child_exit",
    })
    with path.open(encoding="utf-8", newline="") as stream:
        header = stream.readline().strip().split(",")
        row = dict(zip(header, stream.readline().strip().split(","), strict=True))
    assert row["parent_rss_bytes"] == "123"
    assert row["parent_handle_count"] == "17"
    assert row["parent_thread_count"] == "1"


def test_utf8_atomic_json_behavior_survives_sampler_integration(tmp_path: Path) -> None:
    path = tmp_path / "sampler-unicode.json"
    value = {"lead": "II", "unit": "µV", "locale": "café 東京"}
    expected_hash = runner.atomic_write_json(path, value)

    assert json.loads(path.read_text(encoding="utf-8")) == value
    assert expected_hash == runner.sha256_file(path)
