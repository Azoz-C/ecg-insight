"""Read-only input verification and additive Cycle 2 starting seal."""

import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.metadata import version

from research.priority2r_phase3.common import ROOT, digest, read, save

DOCS = ROOT / "docs/priority2r/cycle2"
OUT = ROOT / "backend/research/results/priority2r/cycle2"
P3 = ROOT / "docs/priority2r/phase3"


def inputs():
    assert digest(P3 / "artifact-inventory.json") == (
        "dbcb97bd2e799c4ec96dc1887a1f2ed0ac8e5e3c0281188f15fd0ec298577aa5"
    )
    assert digest(P3 / "phase3-report.md") == (
        "ebca93c4d98ad69a246ca69274910b33218af7b26a276d7495c435d74d1bfb0e"
    )
    expected = read(ROOT / "backend/research/results/priority2r/phase3/input-hashes.json")
    for row in read(P3 / "artifact-inventory.json"):
        expected[row["path"]] = row["sha256"]
    expected.update(read(P3 / "phase3-reproducibility.json")["source_sha256"])
    for name in ("artifact-inventory.json", "phase3-verification.json"):
        expected[(P3 / name).relative_to(ROOT).as_posix()] = digest(P3 / name)
    return expected


def verify(expected):
    def check(item):
        name, checksum = item
        path = ROOT / name
        return None if path.is_file() and digest(path) == checksum else name

    with ThreadPoolExecutor(max_workers=4) as pool:
        failures = [name for name in pool.map(check, expected.items()) if name]
    if failures:
        save(DOCS / "STOP-input-drift.json", {"mismatches": failures})
        raise AssertionError("Frozen input drift: stop without regenerating evidence")


def run():
    expected = inputs()
    verify(expected)
    decision = read(P3 / "phase3-decision.json")
    assert decision["decision"] == "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT"
    assert not decision["candidate_locked"] and not decision["phase4_performed"]
    protocol = read(P3 / "phase3-lock-protocol.json")
    env = read(ROOT / "docs/priority2r/phase1/environment.json")
    packages = {name: version(name) for name in env["packages"]}
    assert packages == env["packages"] and sys.version == env["python"]
    save(OUT / "input-hashes.json", expected)
    save(
        DOCS / "cycle2-start-freeze.json",
        {
            "status": "passed",
            "started_utc": datetime.now(UTC).isoformat(),
            "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "worktree_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
            "verified_files": len(expected),
            "mismatches": [],
            "input_hash_manifest_sha256": digest(OUT / "input-hashes.json"),
            "phase3_report_sha256": digest(P3 / "phase3-report.md"),
            "phase3_inventory_sha256": digest(P3 / "artifact-inventory.json"),
            "phase3_decision": decision,
            "evaluator_sha256": protocol["evaluator_sha256"],
            "protected_source_sha256": protocol["baseline_source_sha256"],
            "candidate_source_sha256": protocol["candidate_source_sha256"],
            "candidate_configuration": protocol["candidate_configuration"],
            "candidate_config_sha256": protocol["candidate_config_sha256"],
            "dataset_manifest_sha256": digest(ROOT / "docs/priority2/dataset-manifest.json"),
            "environment": {"python": sys.version, "platform": platform.platform(), "packages": packages},
            "prior_tests": read(P3 / "phase3-regression-gates.json"),
            "scope": "Development only; no lock, validation or production changes",
            "data_role": "Frozen MIT-BIH/NSTDB and engineering descendants are exposed development",
        },
    )
    print(f"Cycle 2 starting freeze passed: {len(expected)} files", flush=True)


if __name__ == "__main__":
    run()
