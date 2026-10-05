"""Explicit dataset, package, session and worker contracts; no dataset discovery."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import wfdb

ROOT = Path(__file__).resolve().parents[3]
POLICY = {
    "max_active_record_workers": 1,
    "measured_worker_peak_rss_bytes": 261210112,
    "memory_sample_interval_seconds": 0.5,
    "minimum_start_available_system_memory_bytes": 8589934592,
    "one_record_per_fresh_subprocess": True,
    "parent_reserve_bytes": 536870912,
    "stop_if_available_system_memory_below_bytes": 6442450944,
    "worker_peak_budget_bytes": 522420224,
}


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def contained(root: Path, name: str) -> Path:
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or ":" in name:
        raise ValueError("Input path must be relative and contained")
    result = (root / relative).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError("Input path escapes dataset root")
    return result


def validate_descriptor(descriptor: dict, *, verify_files: bool = True) -> None:
    required = {"schema", "dataset_identifier", "version", "dataset_role", "dataset_root",
                "provenance", "records", "files", "manifest_sha256", "expected_record_count",
                "expected_record_channel_count", "channel_policy", "sampling_policy", "unit_policy"}
    if not required <= descriptor.keys() or descriptor["schema"] != "validation-dataset-v1":
        raise ValueError("Invalid dataset descriptor schema")
    if descriptor["channel_policy"] != "all_stored_channels" or descriptor["sampling_policy"] != "native_no_resampling":
        raise ValueError("Unsupported channel or sampling policy")
    if descriptor["unit_policy"] != "frozen_calibrated_physical_units":
        raise ValueError("Unsupported unit policy")
    root = Path(descriptor["dataset_root"])
    if not root.is_absolute() or str(root.resolve()) != str(root):
        raise ValueError("Dataset root must be an explicit canonical absolute path")
    files = descriptor["files"]
    if digest(files) != descriptor["manifest_sha256"]:
        raise ValueError("Manifest hash mismatch")
    if len({f["file"] for f in files}) != len(files):
        raise ValueError("Duplicate manifest file")
    by_file = {f["file"]: f for f in files}
    for f in files:
        path = contained(root, f["file"])
        if not re.fullmatch(r"[0-9a-f]{64}", f["sha256"]):
            raise ValueError("Invalid file hash")
        if verify_files and (path.stat().st_size != f["bytes"] or file_hash(path) != f["sha256"]):
            raise ValueError(f"Manifest input hash mismatch: {f['file']}")
    rows = descriptor["records"]
    if len(rows) != descriptor["expected_record_count"] or len({r["record"] for r in rows}) != len(rows):
        raise ValueError("Record count/order contract invalid")
    if not rows:
        raise ValueError("Empty descriptor")
    channels = 0
    for row in rows:
        name = row["record"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError("Record must be a safe single-component identifier")
        annotator = row["annotation_identifier"]
        if not re.fullmatch(r"[A-Za-z0-9_]+", annotator):
            raise ValueError("Invalid annotation identifier")
        expected = row["expected_files"]
        if len(expected) != len(set(expected)) or not set(expected) <= by_file.keys():
            raise ValueError("Record files absent from manifest")
        if not {name + ".hea", name + "." + annotator} <= set(expected):
            raise ValueError("Missing header/annotation identity")
        metadata = row["metadata"]
        if metadata["record"] != name or metadata["signal_count"] < 1 or metadata["fs"] <= 0:
            raise ValueError("Invalid record metadata")
        channels += metadata["signal_count"]
        if verify_files:
            # rdheader reads the verified local header only, before rdrecord can follow file_name.
            header = wfdb.rdheader(str(root / name))
            if not set(header.file_name) <= set(expected):
                raise ValueError("Header references unmanifested signal files")
            for filename in header.file_name:
                contained(root, filename)
            checks = {"fs": header.fs, "samples": header.sig_len, "signal_count": header.n_sig,
                      "leads": header.sig_name, "physical_units": header.units,
                      "adc_gain_per_mV": header.adc_gain, "baseline": header.baseline}
            if any(metadata[k] != value for k, value in checks.items()):
                raise ValueError(f"Header metadata mismatch: {name}")
    if descriptor["expected_record_channel_count"] is not None and channels != descriptor["expected_record_channel_count"]:
        raise ValueError("Record-channel count mismatch")


def verify_package(package: dict) -> None:
    core = {k: v for k, v in package.items() if k != "package_identity"}
    if digest(core) != package["package_identity"]:
        raise ValueError("Package identity mismatch")
    for key, expected in POLICY.items():
        if package["resource_policy"].get(key) != expected:
            raise ValueError(f"Resource policy changed: {key}")
    for path, expected in package["source_hashes"].items():
        if file_hash(contained(ROOT, path)) != expected:
            raise ValueError(f"Package source drift: {path}")


def session_identity(package: dict, protocol: dict, descriptor: dict) -> dict:
    core = {"package_identity": package["package_identity"], "protocol_sha256": digest(protocol),
            "descriptor_sha256": digest(descriptor), "manifest_sha256": descriptor["manifest_sha256"],
            "dataset_root": descriptor["dataset_root"], "dataset_identifier": descriptor["dataset_identifier"],
            "dataset_version": descriptor["version"], "candidate_id": package["candidate_id"],
            "evaluator_sha256": package["evaluator_sha256"],
            "resource_policy_sha256": digest(package["resource_policy"])}
    return {**core, "identity_sha256": digest(core)}


def make_job(package: dict, protocol: dict, descriptor: dict, record: str, output_root: Path) -> dict:
    row = next(r for r in descriptor["records"] if r["record"] == record)
    return {"package": package, "protocol": protocol, "descriptor": descriptor,
            "session": session_identity(package, protocol, descriptor),
            "dataset_root": descriptor["dataset_root"], "dataset_role": descriptor["dataset_role"],
            "record": record, "annotation_identifier": row["annotation_identifier"],
            "expected_files": {f["file"]: f["sha256"] for f in descriptor["files"] if f["file"] in row["expected_files"]},
            "output_root": str(output_root.resolve())}


def verify_job(job: dict) -> None:
    verify_package(job["package"])
    descriptor = job["descriptor"]
    validate_descriptor(descriptor, verify_files=False)
    expected = make_job(job["package"], job["protocol"], descriptor, job["record"], Path(job["output_root"]))
    if expected != job:
        raise ValueError("Worker job/session identity mismatch")
    # Verify only this job's explicit record inputs; never discover files.
    subset = {**descriptor, "records": [next(r for r in descriptor["records"] if r["record"] == job["record"])],
              "files": [f for f in descriptor["files"] if f["file"] in job["expected_files"]],
              "expected_record_count": 1, "expected_record_channel_count": None}
    subset["manifest_sha256"] = digest(subset["files"])
    validate_descriptor(subset)


def output_identity(job: dict) -> dict:
    return {**job["session"], "record": job["record"], "input_hashes": job["expected_files"]}
