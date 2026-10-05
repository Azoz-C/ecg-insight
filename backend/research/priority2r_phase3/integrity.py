"""Read-only verification of prior seals before any Phase 3 candidate analysis."""

import argparse
import platform
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.metadata import version

from research.priority2r_phase3.common import DOCS, OUT, P1, P2, P2R, ROOT, digest, read, save

ANCHORS = {
    "docs/priority2/artifact-inventory.json": "b0a304d01ef4e008f02dc1a471e27d75ad7c79fadd3cec7fe884799497634041",
    "docs/priority2r/phase2/artifact-inventory.json": "001db0448cf5e77f8a55c7d14cfc6b471951a684ab8f448e3662feabeec069ad",
    "docs/priority2r/README.md": "3be2c0e54b1e820999feb174ad1f8d50d1a7cb1163899436701eaf56a01a3d89",
}


def collect_inputs():
    expected, groups = dict(ANCHORS), Counter()

    def add(name, checksum, group):
        name = str(name).replace("\\", "/")
        if name in expected:
            assert expected[name] == checksum, f"Conflicting input manifest: {name}"
        expected[name] = checksum
        groups[group] += 1

    for name, checksum in ANCHORS.items():
        assert digest(ROOT / name) == checksum, f"STOP: handoff seal changed: {name}"
    for directory, group in ((P2, "priority2_artifacts"), (P2R, "phase2_artifacts")):
        for row in read(directory / "artifact-inventory.json"):
            add(row["path"], row["sha256"], group)
    for name, checksum in read(P1 / "source-hashes.json").items():
        add(name, checksum, "protected_sources")
    for name, checksum in read(P1 / "protected-systems.json")["model_sha256"].items():
        add(name, checksum, "protected_models")
    one = read(P1 / "phase1-verification.json")
    for name, checksum in one["evidence"].items():
        add((P1 / name).relative_to(ROOT), checksum, "phase1_evidence")
    for name, checksum in one["freeze_tools"].items():
        add(name, checksum, "phase1_tools")
    for name, checksum in read(P2R / "phase2-reproducibility.json")["source_sha256"].items():
        add(name, checksum, "phase2_sources_tests")
    for name, checksum in read(P2R / "candidate-registry.json")["source_sha256"].items():
        add(name, checksum, "candidate_sources")
    for name, checksum in read(P2 / "reproducibility.json")["research_source_sha256"].items():
        add(name, checksum, "priority2_sources")
    for database, item in read(P2 / "dataset-manifest.json").items():
        add(item["cache_origin"], item["archive_sha256"], "dataset_archives")
        for name, checksum in item["files_used_sha256"].items():
            add(f"backend/research/datasets/priority2/{database}/{name}", checksum, "dataset_files")
    for name in ("phase1-verification.json",):
        add((P1 / name).relative_to(ROOT), digest(P1 / name), "verification_manifests")
    add(
        (P2R / "phase2-verification.json").relative_to(ROOT),
        digest(P2R / "phase2-verification.json"),
        "verification_manifests",
    )
    assert one["status"] == read(P2R / "phase2-verification.json")["status"] == "passed"
    assert (
        read(P2R / "phase2-verification.json")["artifact_inventory_sha256"]
        == ANCHORS["docs/priority2r/phase2/artifact-inventory.json"]
    )
    return expected, dict(groups)


def verify_map(expected):
    def check(item):
        name, checksum = item
        path = ROOT / name
        actual = digest(path) if path.is_file() else None
        return None if actual == checksum else {"path": name, "expected": checksum, "actual": actual}

    failures = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, problem in enumerate(pool.map(check, expected.items()), 1):
            if problem:
                failures.append(problem)
            if index % 2000 == 0:
                print(f"Input hash verification {index}/{len(expected)}", flush=True)
    if failures:
        save(DOCS / "STOP-input-drift.json", {"status": "failed", "mismatches": failures})
        raise AssertionError("STOP: prior evidence or protected source drift; old files untouched")


def run(final=False, recheck=False):
    expected, groups = collect_inputs()
    if final or recheck:
        assert expected == read(OUT / "input-hashes.json")
    verify_map(expected)
    frozen_env = read(P1 / "environment.json")
    actual_packages = {name: version(name) for name in frozen_env["packages"]}
    assert actual_packages == frozen_env["packages"]
    assert sys.version == frozen_env["python"]
    output = {
        "status": "passed",
        "verified_utc": datetime.now(UTC).isoformat(),
        "distinct_files": len(expected),
        "groups": groups,
        "mismatches": [],
        "handoff_anchors": ANCHORS,
        "prior_evidence_unchanged": True,
        "frontend_unchanged": True,
        "models_unchanged": True,
        "data_role": "MIT-BIH/NSTDB/gap fixtures remain development/exposed; all other annotated ECG quarantined",
        "environment": {"python": sys.version, "platform": platform.platform(), "packages": actual_packages},
        "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        "priority2_import_order_exception": "Existing documented import-only reorder; current pipeline bytes match Phase 1 exactly; no new exception",
    }
    if not final and not recheck:
        save(OUT / "input-hashes.json", expected)
    output["input_hash_manifest_sha256"] = digest(OUT / "input-hashes.json")
    name = (
        "phase3-protected-hashes.json"
        if final
        else "phase3-input-recheck.json"
        if recheck
        else "phase3-input-verification.json"
    )
    save(DOCS / name, output)
    print(f"Passed: {len(expected)} exact input hashes", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    run(args.final, args.recheck)
