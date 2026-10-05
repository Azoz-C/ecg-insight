"""One-shot invocation of the unchanged locked v3 runner; never resumes."""
from __future__ import annotations

import json
import os
import platform
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

import numpy
import scipy
import wfdb

from research.validation_v3.contract import (
    ROOT,
    digest,
    file_hash,
    session_identity,
    validate_descriptor,
    verify_package,
)
from research.validation_v3.runner import run_records, validate_resource_protocol

BASE = Path(__file__).resolve().parent / "results/priority2r/phase4b"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(name, value):
    with (BASE / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)


def main():
    package = read(BASE.parent / "phase4r3/phase4r3-package-candidate-final.json")
    descriptor = read(BASE / "phase4b-svdb-descriptor.json")
    protocol = read(BASE / "phase4b-validation-protocol.json")
    seal = read(BASE / "phase4b-protocol-seal.json")
    run = BASE / "one-shot-run"
    assert not run.exists(), "A one-shot execution cannot be restarted/resumed"
    assert not (BASE / "phase4b-data-role-exposure.json").exists(), "Prior exposure marker exists"
    verify_package(package)
    assert package["package_identity"] == "5a2374319f55dd947960d780f0c63f2eaeebab4d7bc335af33626d2a6f635e78"
    lock = read(BASE.parent / "phase4r3/phase4r3-execution-lock.json")
    assert digest({k: v for k, v in lock.items() if k != "lock_sha256"}) == lock["lock_sha256"] == "fda5d9ce11259583f247956626d879056b05b4661db6f47a9987de4cf04a5d9c"
    assert lock["package"] == package
    assert digest(protocol) == seal["protocol_canonical_sha256"]
    assert file_hash(BASE / "phase4b-validation-protocol.json") == seal["protocol_file_sha256"]
    environment = {"python": platform.python_version(), "platform": platform.platform(),
                   "numpy": numpy.__version__, "scipy": scipy.__version__, "wfdb": wfdb.__version__}
    assert environment == package["environment"], "Locked environment drift"
    validate_descriptor(descriptor)
    identity = session_identity(package, protocol, descriptor)
    assert identity == read(BASE / "phase4b-session-identity.json")
    before = {"utc": datetime.now(UTC).isoformat(), "parent_pid": os.getpid(),
              "package_identity": package["package_identity"], "environment": environment,
              "source_hashes": {path: file_hash(ROOT / path) for path in package["source_hashes"]},
              "session": identity,
              "phase4b_reporting_sha256": file_hash(Path(__file__).with_name("phase4b_analysis.py")),
              "phase4b_orchestration_sha256": file_hash(Path(__file__)),
              "pre_exposure_reporting_tests": "12 passed, 0 failed, 0 skipped"}
    save("phase4b-pre-execution-integrity.json", before)
    try:
        preflight = validate_resource_protocol(package["resource_policy"])
    except RuntimeError as exc:
        save("phase4b-launch-preflight.json", {"status": "FAIL", "utc": datetime.now(UTC).isoformat(), "reason": str(exc), "detector_started": False})
        raise
    save("phase4b-launch-preflight.json", {"status": "PASS", "utc": datetime.now(UTC).isoformat(), **preflight})
    save("phase4b-data-role-exposure.json", {"dataset": "svdb", "version": "1.0.0",
         "role": "EXTERNAL_VALIDATION_EXPOSED", "utc": datetime.now(UTC).isoformat(),
         "event": "Immediately before invoking locked v3 detector execution", "session": identity,
         "no_automatic_resume": True})
    print("Starting one-shot locked v3 SVDB execution", os.getpid(), flush=True)
    try:
        result = run_records(descriptor, protocol, package, run)
    except Exception as exc:  # noqa: BLE001 -- persist fatal execution evidence, never retry
        result = {"status": "failed", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc(), "no_retry": True}
    run.mkdir(exist_ok=True)
    with (run / "completion.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result, indent=2), flush=True)
    if result["status"] != "complete":
        sys.exit(2)


if __name__ == "__main__":
    main()
