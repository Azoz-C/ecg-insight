from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from research.priority2r_phase4 import analyze as legacy_analyze
from research.priority2r_phase4 import run as legacy_run
from research.priority2r_phase4r import runner as runner_module
from research.priority2r_phase4r import worker
from research.priority2r_phase4r.equivalence import compare_record_outputs
from research.priority2r_phase4r.runner import (
    MAX_ACTIVE_RECORD_WORKERS,
    atomic_write_json,
    launch_worker,
    quarantine_failed_stage,
    sha256_file,
    validate_resource_protocol,
    verify_complete_record,
    verify_resource_identity_contract,
)
from research.priority2r_phase4r.trace_audit import (
    DecisionFingerprinter,
    changed_decision_rows,
    differing_samples,
)


def test_utf8_json_round_trip_and_canonical_hash_are_stable(tmp_path: Path) -> None:
    value = {
        "role": "EXTERNAL VALIDATION — NOW EXPOSED",
        "units": "µV",
        "text": "café 東京",
        "nested": {"z": 2, "a": 1},
    }
    path = tmp_path / "unicode.json"
    first_hash = atomic_write_json(path, value)
    assert path.read_bytes().decode("utf-8")
    assert json.loads(path.read_text(encoding="utf-8")) == value
    second_hash = atomic_write_json(path, value)
    assert first_hash == second_hash == hashlib.sha256(path.read_bytes()).hexdigest()
    assert list(tmp_path.glob("*.tmp")) == []


def test_atomic_json_replace_retries_windows_reader_collision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_replace = runner_module.os.replace
    attempts = 0

    def collide_twice(source: object, target: object) -> None:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise PermissionError("simulated Windows reader collision")
        real_replace(source, target)

    monkeypatch.setattr(runner_module.os, "replace", collide_twice)
    path = tmp_path / "atomic.json"
    atomic_write_json(path, {"stable": True})
    assert attempts == 3
    assert json.loads(path.read_text(encoding="utf-8")) == {"stable": True}
    assert list(tmp_path.glob("*.tmp")) == []


def test_phase4_text_and_json_readers_specify_utf8() -> None:
    root = Path(__file__).resolve().parents[1]
    for directory in (
        root / "research/priority2r_phase4",
        root / "research/priority2r_phase4r",
    ):
        for path in directory.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            assert ".read_text()" not in source, path
    phase4_tests = (root / "tests/test_priority2r_phase4.py").read_text(encoding="utf-8")
    assert ".read_text()" not in phase4_tests


def test_decision_fingerprints_are_ordered_and_constant_per_sample() -> None:
    first = DecisionFingerprinter()
    second = DecisionFingerprinter()
    first.add({"sample_local": 4, "decision": "accepted", "accepted": True})
    first.add({"sample_local": 4, "decision": "refractory_rejection", "accepted": False})
    second.add({"sample_local": 4, "decision": "accepted", "accepted": True})
    second.add({"sample_local": 9, "decision": "accepted", "accepted": True})
    first_rows, second_rows = first.fingerprints(), second.fingerprints()
    assert first.event_count == 2
    assert len(first_rows) == 1
    assert differing_samples(first_rows, second_rows) == {4, 9}
    reversed_order = DecisionFingerprinter()
    reversed_order.add({"sample_local": 4, "decision": "refractory_rejection", "accepted": False})
    reversed_order.add({"sample_local": 4, "decision": "accepted", "accepted": True})
    assert reversed_order.fingerprints()[4] != first_rows[4]


def test_streamed_changed_decision_rows_match_frozen_legacy_audit() -> None:
    refs = np.array([100], dtype=np.int64)
    identity = {
        "patient_id": 1, "record": "I01", "channel": 0, "lead": "I", "fs": 360.0,
    }
    c_event = {
        "sample_local": 105, "sample_global": 105, "span_start": 0, "span_end": 500,
        "span_index": 0, "decision_sequence": 0, "decision": "accepted",
        "accepted": True, "initial_state_ablation": True, "energy": 2.0,
        "threshold": 1.0, "previous_qrs_local": 0,
    }
    c_state_event = {
        "sample_local": 105, "sample_global": 105, "span_start": 0, "span_end": 500,
        "span_index": 0, "decision_sequence": 1, "state_update": "noise",
        "before": [2.0], "after": [1.0],
    }
    f_event = {
        "sample_local": 105, "sample_global": 105, "span_start": 0, "span_end": 500,
        "span_index": 0, "decision_sequence": 0, "decision": "refractory_rejection",
        "accepted": False, "energy": 2.0, "threshold": 1.0,
        "previous_qrs_local": 80,
    }
    f_state_event = {
        "sample_local": 105, "sample_global": 105, "span_start": 0, "span_end": 500,
        "span_index": 0, "decision_sequence": 1, "state_update": "noise",
        "before": [2.0], "after": [1.0],
    }
    c03 = {
        "decisions": [c_event], "detections": [105],
        "initial_states": [{"last_qrs_sample": -100}],
    }
    faithful = {"decisions": [f_event], "detections": [400], "initial_states": [{}]}
    c_score = {
        "matches": {"0": 5}, "fp_samples": [], "eligible_reference_indices": [0],
    }
    f_score = {
        "matches": {}, "fp_samples": [400], "eligible_reference_indices": [0],
    }
    expected = legacy_run.changed_decisions(
        c03, faithful, c_score, f_score, refs, 360.0, identity
    )
    actual = list(changed_decision_rows(
        c03, faithful, c_score, f_score, refs, 360.0, identity,
        {0: {105}}, {0: {105: [c_event]}}, {0: {105: [f_event]}},
        ref_period_seconds=legacy_run.REF_PERIOD_SECONDS,
    ))
    actual_with_unfiltered_state_events = list(changed_decision_rows(
        c03, faithful, c_score, f_score, refs, 360.0, identity,
        {0: {105}}, {0: {105: [c_state_event, c_event]}},
        {0: {105: [f_state_event, f_event]}},
        ref_period_seconds=legacy_run.REF_PERIOD_SECONDS,
    ))
    assert actual == expected
    assert actual_with_unfiltered_state_events == expected


def _write_complete_record(path: Path, identity: str = "identity-a") -> None:
    path.mkdir(parents=True)
    (path / "record.json").write_text('{"record":"I01"}\n', encoding="utf-8")
    (path / "changed-decisions.jsonl").write_text("", encoding="utf-8")
    atomic_write_json(path / "complete.json", {
        "status": "complete",
        "record": "I01",
        "identity_sha256": identity,
        "record_json_sha256": sha256_file(path / "record.json"),
        "changed_decisions_sha256": sha256_file(path / "changed-decisions.jsonl"),
    })


def test_resume_requires_matching_identity_and_all_output_hashes(tmp_path: Path) -> None:
    record = tmp_path / "records/I01"
    _write_complete_record(record)
    assert verify_complete_record(record, "identity-a") == (True, "verified")
    assert verify_complete_record(record, "identity-b")[0] is False
    (record / "record.json").write_text('{"record":"tampered"}\n', encoding="utf-8")
    valid, reason = verify_complete_record(record, "identity-a")
    assert not valid
    assert reason == "record output hash mismatch"


def test_injected_memoryerror_cannot_mark_current_record_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prior = tmp_path / "records/I01"
    _write_complete_record(prior)
    stage = tmp_path / "staging/I02-attempt"
    stage.mkdir(parents=True)
    atomic_write_json(stage / "worker-input.json", {
        "record": "I02", "metadata": {}, "identity": {"identity_sha256": "identity-a"},
    })

    def fail_record(*args: object, **kwargs: object) -> dict:
        raise MemoryError("controlled test fault")

    monkeypatch.setattr(worker, "write_record_stage", fail_record)
    monkeypatch.setattr(sys, "argv", ["worker", "--record", "I02", "--stage-dir", str(stage)])
    with pytest.raises(MemoryError, match="controlled test fault"):
        worker.main()
    failure = json.loads((stage / "worker-failure.json").read_text(encoding="utf-8"))
    assert failure["exception_type"] == "MemoryError"
    assert not (stage / "complete.json").exists()
    assert verify_complete_record(prior, "identity-a") == (True, "verified")
    moved = quarantine_failed_stage(stage, tmp_path / "quarantine", "I02")
    assert moved.is_dir()
    assert not stage.exists()
    assert not (moved / "complete.json").exists()


def test_worker_abnormal_exit_is_failure_and_worker_is_reaped(tmp_path: Path) -> None:
    stage = tmp_path / "staging/I01"
    stage.mkdir(parents=True)
    result = launch_worker(
        [sys.executable, "-c", "import os; os._exit(23)"],
        record="I01",
        stage_dir=stage,
        log_path=tmp_path / "logs/I01.log",
        memory_csv=tmp_path / "memory.csv",
    )
    assert result["exit_code"] == 23
    assert result["worker_pid"] > 0
    assert not (stage / "complete.json").exists()


def test_parent_does_not_race_worker_progress_replacement(tmp_path: Path) -> None:
    stage = tmp_path / "staging/I01"
    stage.mkdir(parents=True)
    progress = stage / "progress.json"
    script = (
        "import json, os, time\n"
        "from pathlib import Path\n"
        f"path = Path({str(progress)!r})\n"
        "for i in range(100):\n"
        "    temp = path.with_name(f'.progress-{i}.tmp')\n"
        "    temp.write_text(json.dumps({'stage': str(i)}), encoding='utf-8')\n"
        "    os.replace(temp, path)\n"
        "    time.sleep(0.01)\n"
    )
    result = launch_worker(
        [sys.executable, "-c", script],
        record="I01",
        stage_dir=stage,
        log_path=tmp_path / "logs/I01.log",
        memory_csv=tmp_path / "memory.csv",
    )
    assert result["exit_code"] == 0
    assert result["monitor_error"] is None
    assert result["last_progress"]["stage"] == "99"


def test_record_queue_is_hard_bounded_to_one_worker() -> None:
    assert MAX_ACTIVE_RECORD_WORKERS == 1
    source = (Path(__file__).resolve().parents[1]
              / "research/priority2r_phase4r/runner.py").read_text(encoding="utf-8")
    assert "ProcessPoolExecutor" not in source


def test_resource_protocol_uses_measured_peak_and_reserve_formula() -> None:
    protocol = {
        "stop_if_available_system_memory_below_bytes": 100,
        "minimum_start_available_system_memory_bytes": 200,
        "measured_worker_peak_rss_bytes": 25,
        "worker_peak_budget_bytes": 50,
        "parent_reserve_bytes": 50,
        "max_active_record_workers": 1,
        "memory_sample_interval_seconds": 0.5,
    }
    result = validate_resource_protocol(protocol, available_memory_bytes=450)
    assert result["safe_workers_by_memory_formula"] == 6
    assert result["selected_workers"] == 1
    with pytest.raises(RuntimeError, match="below the sealed Phase4R start budget"):
        validate_resource_protocol(protocol, available_memory_bytes=150)


def test_resource_protocol_must_match_frozen_runner_manifest() -> None:
    sources = {"runner.py": "source-hash"}
    manifest = {
        "schema": "test",
        "created_utc": "fixed",
        "source_sha256_by_path": sources,
        "source_count": 1,
    }
    from research.priority2r_phase4r.runner import canonical_sha256

    manifest["manifest_sha256"] = canonical_sha256(manifest)
    identity = {
        "runner_source_sha256_by_path": sources,
        "candidate_configuration_sha256": "candidate",
        "evaluator_sha256": "evaluator",
        "protocol_sha256": "protocol",
        "dataset_manifest_sha256": "dataset",
    }
    baseline = {"identity_sha256": "baseline"}
    resource = {"code_and_science_identity": {
        "baseline_identity_without_resource_protocol_sha256": "baseline",
        "runner_source_sha256_by_path": sources,
        "candidate_configuration_sha256": "candidate",
        "evaluator_sha256": "evaluator",
        "protocol_sha256": "protocol",
        "dataset_manifest_sha256": "dataset",
        "runner_source_manifest_sha256": manifest["manifest_sha256"],
    }}
    verify_resource_identity_contract(resource, identity, baseline, manifest)
    identity["runner_source_sha256_by_path"] = {"runner.py": "changed"}
    with pytest.raises(ValueError, match="runner_source_sha256_by_path"):
        verify_resource_identity_contract(resource, identity, baseline, manifest)


def test_phase4_bootstrap_stays_patient_clustered_and_deterministic() -> None:
    # Each patient's records/leads have already been summed into one cluster row.
    grouped = {
        1: {"current": {"tp": 8, "fp": 2, "fn": 2}, "c03": {"tp": 9, "fp": 2, "fn": 1}},
        2: {"current": {"tp": 6, "fp": 1, "fn": 4}, "c03": {"tp": 7, "fp": 1, "fn": 3}},
        3: {"current": {"tp": 4, "fp": 3, "fn": 6}, "c03": {"tp": 5, "fp": 3, "fn": 5}},
    }
    protocol_hash = "bd4d3e49feaf02bf25f45c4b3390a3820bc1a14d8aa1b11e33470707d41c0f77"
    first = legacy_analyze.bootstrap(grouped, protocol_hash)
    second = legacy_analyze.bootstrap(grouped, protocol_hash)
    assert first == second
    assert first["patient_ids"] == [1, 2, 3]
    assert first["patient_count"] == 3
    assert first["seed"] == int(protocol_hash[:16], 16)
    assert first["replicates"] == 10000
    assert first["resampling_unit"] == "official source patient; all records/leads retained per draw"
    assert all(len(values) == 10000 for values in first["replicate_deltas"].values())


def test_equivalence_comparator_accepts_an_exact_small_fixture() -> None:
    row = {
        "record": "I01", "patient_id": 1, "annotation_count": 1,
        "included_reference_count": 1, "excluded_symbols": {}, "references": [100],
        "symbols": ["N"], "flutter": [], "boundary_selected_reference_sample": None,
        "leads": [{
            "identity": {"record": "I01", "channel": 0, "lead": "I"},
            "status": "scored", "units": "mV", "conversion_to_mV": 1.0,
            "spans": [[0, 200]], "nonfinite_samples": 0, "reference_support": 1,
            "algorithms": {}, "scores": {}, "changed_decisions": [],
        }],
        "boundary": [{
            "status": "scored", "changed_decisions": [],
            "algorithms": {"c03": {"runtime_seconds": 1.0, "detections": [100]}},
        }],
    }
    new = {
        **{key: value for key, value in row.items() if key != "leads"},
        "schema": "phase4r-record-v2",
        "data_role": "EXPOSED ENGINEERING / DEBUG ONLY",
        "leads": [{
            **{key: value for key, value in row["leads"][0].items()
               if key != "changed_decisions"},
            "changed_decisions_artifact": "changed-decisions.jsonl",
            "changed_decisions_count": 0,
        }],
        "boundary": [{
            "status": "scored", "changed_decisions_artifact": "changed-decisions.jsonl",
            "changed_decisions_count": 0,
            "algorithms": {"c03": {"runtime_seconds": 99.0, "detections": [100]}},
        }],
    }
    assert compare_record_outputs(row, new, []) == []
    new["boundary"][0]["algorithms"]["c03"]["detections"] = [101]
    assert compare_record_outputs(row, new, [])
