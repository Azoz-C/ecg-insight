"""Synthetic-only tests of generic inputs and session isolation."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest
import wfdb

from research.validation_v3 import contract as c
from research.validation_v3 import runner


def fixture_descriptor(root, counts=(1, 3), frequencies=(100, 200)):
    rows, files = [], []
    for i, (channels, fs) in enumerate(zip(counts, frequencies, strict=True)):
        name = f"mock_{i}"
        wfdb.wrsamp(name, fs=fs, units=["mV"] * channels,
                    sig_name=[f"signal_{j}" for j in range(channels)],
                    p_signal=np.zeros((fs * 2, channels)), fmt=["16"] * channels,
                    adc_gain=[200.] * channels, baseline=[0] * channels, write_dir=str(root))
        wfdb.wrann(name, "ref", sample=np.array([fs]), symbol=["N"], write_dir=str(root))
        expected = [f"{name}.{ext}" for ext in ("hea", "dat", "ref")]
        for f in expected:
            path = root / f
            files.append({"file": f, "sha256": c.file_hash(path), "bytes": path.stat().st_size})
        header = wfdb.rdheader(str(root / name))
        rows.append({"record": name, "expected_files": expected, "annotation_identifier": "ref",
                     "metadata": {"record": name, "fs": fs, "samples": fs * 2, "signal_count": channels,
                                  "leads": header.sig_name, "physical_units": header.units,
                                  "adc_gain_per_mV": header.adc_gain, "baseline": header.baseline}})
    return {"schema": "validation-dataset-v1", "dataset_identifier": "synthetic_generalization",
            "version": "fixture", "dataset_role": "SYNTHETIC_TEST", "dataset_root": str(root.resolve()),
            "provenance": {"source": "synthetic"}, "records": rows, "files": files,
            "manifest_sha256": c.digest(files), "expected_record_count": len(rows),
            "expected_record_channel_count": sum(counts), "channel_policy": "all_stored_channels",
            "sampling_policy": "native_no_resampling", "unit_policy": "frozen_calibrated_physical_units"}


def package():
    value = {"resource_policy": c.POLICY, "source_hashes": {}, "candidate_id": "R2R-C03",
             "evaluator_sha256": "synthetic-test"}
    return {**value, "package_identity": c.digest(value)}


@pytest.mark.parametrize("count", [1, 2, 4])
def test_generality(tmp_path, count):
    descriptor = fixture_descriptor(tmp_path, tuple(range(1, count + 1)), tuple(100 + 20*i for i in range(count)))
    c.validate_descriptor(descriptor)
    assert descriptor["expected_record_channel_count"] == sum(range(1, count + 1))


def test_manifest_tampering(tmp_path):
    descriptor = fixture_descriptor(tmp_path)
    path = tmp_path / descriptor["files"][1]["file"]
    path.write_bytes(path.read_bytes() + b"x")
    with pytest.raises(ValueError, match="hash mismatch"):
        c.validate_descriptor(descriptor)


@pytest.mark.parametrize("change", ["root", "order", "file", "annotation", "protocol", "package"])
def test_session_substitution(tmp_path, change):
    descriptor = fixture_descriptor(tmp_path)
    pkg, protocol = package(), {"protocol": 1}
    old = c.session_identity(pkg, protocol, descriptor)
    if change == "root":
        descriptor["dataset_root"] += "_other"
    elif change == "order":
        descriptor["records"].reverse()
    elif change == "file":
        descriptor["files"][0]["sha256"] = "0" * 64
    elif change == "annotation":
        descriptor["records"][0]["annotation_identifier"] = "other"
    elif change == "protocol":
        protocol["protocol"] = 2
    else:
        pkg["package_identity"] = "different"
    new = c.session_identity(pkg, protocol, descriptor)
    assert new["identity_sha256"] != old["identity_sha256"]
    output = tmp_path / "completed"
    output.mkdir()
    (output / "record.json").write_text("{}")
    (output / "changed-decisions.jsonl").write_text("")
    (output / "complete.json").write_text(json.dumps({"status": "complete",
        "identity_sha256": old["identity_sha256"], "record_json_sha256": c.file_hash(output / "record.json"),
        "changed_decisions_sha256": c.file_hash(output / "changed-decisions.jsonl")}))
    assert runner.verify_complete_record(output, old["identity_sha256"])[0]
    assert not runner.verify_complete_record(output, new["identity_sha256"])[0]


def test_worker_passes_native_metadata_and_all_channels(tmp_path, monkeypatch):
    descriptor = fixture_descriptor(tmp_path)
    seen = []
    def process(raw, fs, refs, symbols, flutter, identity, units, sidecar, **kwargs):
        seen.append((fs, identity["channel"], units, len(raw)))
        return {"status": "synthetic_probe"}
    monkeypatch.setattr(runner, "process_one_lead", process)
    monkeypatch.setattr(runner, "process_boundary_challenge", lambda *a, **k: {"status": "synthetic_probe"})
    for row in descriptor["records"]:
        stage = tmp_path / (row["record"] + "_out")
        job = c.make_job(package(), {}, descriptor, row["record"], stage)
        runner.write_record_stage(row["record"], row["metadata"], stage, job["session"], job=job)
        result = json.loads((stage / "record.json").read_text())
        assert len(result["leads"]) == row["metadata"]["signal_count"]
        assert result["patient_id"] is None
        assert result["validation_input"] == c.output_identity(job)
    assert seen == [(100, 0, "mV", 200), (200, 0, "mV", 400), (200, 1, "mV", 400), (200, 2, "mV", 400)]


def test_job_rejects_mutation(tmp_path):
    descriptor = fixture_descriptor(tmp_path)
    job = c.make_job(package(), {}, descriptor, "mock_0", tmp_path / "out")
    c.verify_job(job)
    changed = copy.deepcopy(job)
    changed["annotation_identifier"] = "wrong"
    with pytest.raises(ValueError, match="job/session"):
        c.verify_job(changed)


def test_path_escape(tmp_path):
    with pytest.raises(ValueError, match="contained"):
        c.contained(tmp_path, "../unlisted")


def test_scientific_helpers_are_ast_identical():
    import ast

    from research.validation_v3 import science_bridge
    root = Path(__file__).resolve().parents[1]
    source = ast.parse((root / "research/priority2r_phase4/run.py").read_text(encoding="utf-8"))
    target = ast.parse(Path(science_bridge.__file__).read_text(encoding="utf-8"))
    original = {n.name: ast.dump(n) for n in source.body if isinstance(n, ast.FunctionDef)}
    for node in target.body:
        if isinstance(node, ast.FunctionDef):
            assert ast.dump(node) == original[node.name]


def test_fault_never_commits(tmp_path, monkeypatch):
    descriptor = fixture_descriptor(tmp_path, (1,), (100,))
    monkeypatch.setattr(runner, "process_one_lead", lambda *a, **k: {"status": "probe"})
    monkeypatch.setattr(runner, "process_boundary_challenge", lambda *a, **k: {"status": "probe"})
    stage = tmp_path / "stage"
    job = c.make_job(package(), {}, descriptor, "mock_0", stage)
    with pytest.raises(MemoryError, match="Injected"):
        runner.write_record_stage("mock_0", descriptor["records"][0]["metadata"], stage,
                                  job["session"], job=job, fault_at="after_first_lead")
    assert not (stage / "complete.json").exists()
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir()
    moved = runner.quarantine_failed_stage(stage, quarantine, "mock_0")
    assert moved.is_dir() and not stage.exists()
    assert not runner.verify_complete_record(moved, job["session"]["identity_sha256"])[0]


def test_header_cannot_redirect_to_unlisted_signal(tmp_path):
    descriptor = fixture_descriptor(tmp_path)
    path = tmp_path / "mock_0.hea"
    path.write_text(path.read_text().replace("mock_0.dat", "unlisted.dat"))
    descriptor["files"][0].update(sha256=c.file_hash(path), bytes=path.stat().st_size)
    descriptor["manifest_sha256"] = c.digest(descriptor["files"])
    with pytest.raises(ValueError, match="unmanifested"):
        c.validate_descriptor(descriptor)


def test_protected_sampler_ast_identical():
    import ast

    old = Path(__file__).resolve().parents[1] / "research/priority2r_phase4r/runner.py"
    original = {n.name: ast.dump(n) for n in ast.parse(old.read_text(encoding="utf-8")).body
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    new = {n.name: ast.dump(n) for n in ast.parse(Path(runner.__file__).read_text(encoding="utf-8")).body
           if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for name in ("_ProcessMemoryCounters", "_MemoryStatusEx", "_windows_memory_api", "_system_memory",
                 "_process_memory", "atomic_write_json", "verify_complete_record", "quarantine_failed_stage",
                 "validate_resource_protocol", "process_one_lead", "_fingerprint_xqrs"):
        assert new[name] == original[name], name
