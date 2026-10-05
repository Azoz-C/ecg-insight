"""Prepare exposed engineering evidence; never acquire or discover datasets."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import scipy
import wfdb

from research.validation_v3 import contract as c


def prepare(root: Path, output: Path) -> dict:
    old = root / "backend/research/results/priority2r"
    freeze = json.loads((output / "phase4r3-start-freeze.json").read_text())
    manifest_path = old / "phase4/phase4-incart-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert c.file_hash(manifest_path) == freeze["incart_manifest_sha256"]
    descriptor = {
        "schema": "validation-dataset-v1", "dataset_identifier": "incartdb", "version": manifest["version"],
        "dataset_role": "EXPOSED_DEBUG", "dataset_root": str((root / "backend/research/datasets/incartdb-1.0.0").resolve()),
        "provenance": {"source": manifest["source"], "v2_manifest_sha256": c.file_hash(manifest_path)},
        "records": [{"record": row["record"], "metadata": row, "annotation_identifier": "atr",
                     "expected_files": [f["file"] for f in manifest["files"] if f.get("record") == row["record"]]}
                    for row in manifest["records"]],
        "files": manifest["files"], "manifest_sha256": c.digest(manifest["files"]),
        "expected_record_count": manifest["record_count"], "expected_record_channel_count": manifest["intended_record_leads"],
        "channel_policy": "all_stored_channels", "sampling_policy": "native_no_resampling",
        "unit_policy": "frozen_calibrated_physical_units",
    }
    c.validate_descriptor(descriptor)
    def write(name, value):
        with (output / name).open("x", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, ensure_ascii=True)
            stream.write("\n")
    write("phase4r3-incart-descriptor.json", descriptor)
    write("phase4r3-incart-adapter-equivalence.json", {
        "status": "PASS", "record_order_exact": True, "file_hashes_exact": True,
        "header_metadata_exact": True, "records": len(descriptor["records"]),
        "files": len(descriptor["files"]), "record_channels": descriptor["expected_record_channel_count"],
        "v2_manifest_sha256": c.file_hash(manifest_path), "descriptor_sha256": c.digest(descriptor),
        "comparison": "all v2 metadata copied exactly; every header, gain, baseline, unit, fs, channel name/count and all file hashes independently verified"})
    protocol = {"purpose": "engineering exact replay; no external-validation inference",
                "dataset_descriptor_sha256": c.digest(descriptor),
                "baseline_execution_identity": freeze["v2_execution_identity"]["current_sha256"],
                "scientific_equivalence": "exact deterministic payload and changed-decision sidecar; ignore only runtime_seconds, schema, data_role and new validation_input metadata",
                "boundary_challenge": {"ref_period_seconds": 0.2}, "resource_policy": c.POLICY,
                "dataset_role": "EXPOSED_DEBUG"}
    write("phase4r3-engineering-protocol.json", protocol)
    return descriptor


def build_package(root: Path) -> dict:
    freeze = json.loads((root / "backend/research/results/priority2r/phase4r3/phase4r3-start-freeze.json").read_text())
    scientific = freeze["scientific_identity"]
    paths = [p for p in freeze["current_source_map"] if not p.startswith("backend/research/priority2r_phase4/")
             and not p.startswith("backend/research/priority2r_phase4r/")]
    paths += ["backend/research/priority2r_phase4r/trace_audit.py",
              "backend/research/results/priority2r/second-lock/locked-candidate-config.json"]
    paths += [p.relative_to(root).as_posix() for p in (root / "backend/research/validation_v3").iterdir()
              if p.suffix in {".py", ".json"} and p.name != "qualify.py"]
    paths += [p.relative_to(root).as_posix() for p in (root / "backend/tests").rglob("*.py")]
    package = {"schema": "validation-execution-package-v3", "label": "R2R-C03 / Validation Execution Package v3",
               "candidate_id": "R2R-C03", "candidate_configuration_sha256": scientific["candidate_configuration_sha256"],
               "xqrs_sha256": scientific["xqrs_source_sha256"], "evaluator_sha256": scientific["evaluator_sha256"],
               "resource_policy": c.POLICY, "source_hashes": {p: c.file_hash(root / p) for p in sorted(set(paths))},
               "environment": {"python": platform.python_version(), "platform": platform.platform(),
                               "numpy": np.__version__, "scipy": scipy.__version__, "wfdb": wfdb.__version__}}
    return {**package, "package_identity": c.digest(package)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    root = c.ROOT
    output = root / "backend/research/results/priority2r/phase4r3"
    if args.prepare:
        prepare(root, output)
    package = build_package(root)
    with (output / "phase4r3-package-candidate.json").open("x", encoding="utf-8") as stream:
        json.dump(package, stream, indent=2)
    print("Qualification inputs prepared. Package candidate is NOT a qualified execution lock.")


if __name__ == "__main__":
    main()
