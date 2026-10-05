"""Required Cycle 2 regression gates and final read-only integrity seal."""

import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from research.priority2r_phase3.common import ROOT, digest, read, save

DOCS = ROOT / "docs/priority2r/cycle2"
OUT = ROOT / "backend/research/results/priority2r/cycle2"
P3 = ROOT / "docs/priority2r/phase3"


def command(name, args, cwd):
    log = OUT / "verification" / f"{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    with log.open("x", encoding="utf-8") as stream:
        result = subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, check=False)
    evidence = {
        "command": args,
        "cwd": str(cwd),
        "exit_code": result.returncode,
        "seconds": time.perf_counter() - started,
        "log": log.relative_to(ROOT).as_posix(),
        "log_sha256": digest(log),
    }
    save(DOCS / "commands" / f"{name}.json", evidence)
    print(f"{name}: exit {result.returncode}", flush=True)
    if result.returncode:
        print(log.read_text(encoding="utf-8")[-16000:], flush=True)
        raise AssertionError(f"Required gate failed: {name}")
    return evidence


def test_command(name, selection):
    junit = OUT / "verification" / f"{name}.xml"
    command(
        name,
        [sys.executable, "-m", "pytest", *selection, f"--junitxml={junit}"],
        ROOT / "backend",
    )
    suites = ET.parse(junit).getroot().findall("testsuite")
    counts = {
        key: sum(int(suite.attrib.get(key, 0)) for suite in suites)
        for key in ("tests", "failures", "errors", "skipped")
    }
    assert not counts["failures"] and not counts["errors"] and not counts["skipped"]
    counts["passed"] = counts["tests"]
    save(DOCS / f"{name}-counts.json", counts)
    return counts


def gates():
    start = read(DOCS / "cycle2-start-freeze.json")
    assert start["status"] == "passed" and start["verified_files"] == 25529
    assert digest(P3 / "phase3-report.md") == start["phase3_report_sha256"]
    assert digest(P3 / "artifact-inventory.json") == start["phase3_inventory_sha256"]
    full = test_command("cycle2-full-backend", [])
    evaluator = test_command("cycle2-evaluator", ["-q", "tests/test_priority2_evaluation.py"])
    priority2r = test_command(
        "cycle2-priority2r-regression",
        [
            "-q",
            "tests/test_priority2r_trace.py",
            "tests/test_priority2r_candidates.py",
            "tests/test_priority2r_summaries.py",
            "tests/test_priority2r_phase3.py",
        ],
    )
    cycle2 = test_command("cycle2-diagnostics", ["-q", "tests/test_priority2r_cycle2.py"])
    lint = command("cycle2-ruff", [sys.executable, "-m", "ruff", "check", "."], ROOT / "backend")
    diff = command("cycle2-git-diff-check", ["git", "diff", "--check"], ROOT)
    save(
        DOCS / "cycle2-regression-gates.json",
        {
            "status": "passed",
            "full_backend": full,
            "frozen_evaluator": evaluator,
            "priority2r_regression": priority2r,
            "cycle2": cycle2,
            "ruff": lint,
            "git_diff_check": diff,
            "tests_or_tolerances_weakened": False,
            "production_changed": False,
        },
    )


def verify_protected():
    start = read(DOCS / "cycle2-start-freeze.json")
    frozen = read(OUT / "input-hashes.json")
    assert len(frozen) == start["verified_files"]

    def check(item):
        name, checksum = item
        path = ROOT / name
        return name if not path.is_file() or digest(path) != checksum else None

    with ThreadPoolExecutor(max_workers=8) as pool:
        mismatches = [name for name in pool.map(check, frozen.items()) if name]
    assert not mismatches, f"Frozen input drift: {mismatches[:20]}"

    p3_inventory = read(P3 / "artifact-inventory.json")
    listed = {item["path"]: item["sha256"] for item in p3_inventory}
    actual = {
        path.relative_to(ROOT).as_posix(): digest(path)
        for folder in (P3, ROOT / "backend/research/results/priority2r/phase3")
        for path in folder.rglob("*")
        if path.is_file() and path.name not in {"artifact-inventory.json", "phase3-verification.json"}
    }
    assert len(listed) == 780 and listed == actual, "Phase 3 inventory drift or unlisted artifacts"
    assert digest(P3 / "phase3-report.md") == "ebca93c4d98ad69a246ca69274910b33218af7b26a276d7495c435d74d1bfb0e"
    assert digest(P3 / "artifact-inventory.json") == "dbcb97bd2e799c4ec96dc1887a1f2ed0ac8e5e3c0281188f15fd0ec298577aa5"
    phase3_decision = read(P3 / "phase3-decision.json")
    assert phase3_decision["decision"] == "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT"
    assert phase3_decision["candidate_locked"] is False and phase3_decision["phase4_performed"] is False
    registry = read(DOCS / "cycle2-candidate-registry.json")
    assert registry["candidate_count"] == 0 and not registry["candidate_lock"] and not registry["phase4"]
    assert not registry["production"]
    quarantine = read(DOCS / "cycle2-start-freeze.json")["scope"]
    assert "no lock, validation or production changes" in quarantine
    for name in (
        "cycle2-candidate-full-results.csv",
        "cycle2-candidate-gap-results.csv",
        "cycle2-candidate-symbol-results.csv",
        "cycle2-candidate-record-results.csv",
        "cycle2-candidate-nstdb-results.csv",
    ):
        assert len((DOCS / name).read_text(encoding="utf-8").splitlines()) == 1
    return {"cycle2_frozen_inputs": len(frozen), "phase3_artifacts": len(listed), "mismatches": []}


def finalize():
    assert read(DOCS / "cycle2-regression-gates.json")["status"] == "passed"
    protected = verify_protected()
    source_files = sorted((ROOT / "backend/research/priority2r_cycle2").glob("*.py"))
    test_file = ROOT / "backend/tests/test_priority2r_cycle2.py"
    source_hashes = {
        path.relative_to(ROOT).as_posix(): digest(path) for path in source_files + [test_file]
    }
    save(
        DOCS / "cycle2-reproducibility.json",
        {
            "source_sha256": source_hashes,
            "start_freeze_sha256": digest(DOCS / "cycle2-start-freeze.json"),
            "experiment_plan_sha256": digest(DOCS / "cycle2-experiment-plan.json"),
            "post_discovery_oracle_plan_sha256": digest(DOCS / "cycle2-post-discovery-oracle-plan.json"),
            "data_role": "Exposed development only; no independent validation data accessed",
            "production_changed": False,
            "candidate_count": 0,
        },
    )
    folders = (DOCS, OUT)
    inventory = [
        {
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": digest(path),
        }
        for folder in folders
        for path in sorted(folder.rglob("*"))
        if path.is_file() and path.name not in {"cycle2-artifact-inventory.json", "cycle2-verification.json"}
    ]
    save(DOCS / "cycle2-artifact-inventory.json", inventory)
    save(
        DOCS / "cycle2-verification.json",
        {
            "status": "passed",
            "completed_utc": datetime.now(UTC).isoformat(),
            "artifact_count": len(inventory),
            "artifact_inventory_sha256": digest(DOCS / "cycle2-artifact-inventory.json"),
            "protected_inputs": protected,
            "phase3_evidence_unchanged": True,
            "candidate_count": 0,
            "candidate_lock": False,
            "phase4": False,
            "production_rollout": False,
            "classification": "ROOT CAUSES IMPROVED, BUT NO DEFENSIBLE REMEDIATION CANDIDATE YET",
        },
    )
    print(f"Cycle 2 sealed: {len(inventory)} artifacts", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("gates", "finalize"))
    {"gates": gates, "finalize": finalize}[parser.parse_args().stage]()
