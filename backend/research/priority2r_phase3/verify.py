"""Required regression commands and final Phase 3 artifact seal."""

import argparse
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from research.priority2r_phase3.common import DOCS, OUT, ROOT, digest, read, require_protocol, save


def command(name, args, cwd):
    path = OUT / "verification" / f"{name}.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    with path.open("x", encoding="utf-8") as stream:
        result = subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, check=False)
    metadata = {
        "command": args,
        "cwd": str(cwd),
        "exit_code": result.returncode,
        "seconds": time.perf_counter() - start,
        "log": path.relative_to(ROOT).as_posix(),
        "log_sha256": digest(path),
    }
    save(DOCS / "commands" / f"{name}.json", metadata)
    print(f"{name}: exit {result.returncode}", flush=True)
    if result.returncode:
        print(path.read_text(encoding="utf-8")[-12000:], flush=True)
        raise AssertionError(f"Required gate failed: {name}")


def test_command(name, selection):
    path = OUT / "verification" / f"{name}.xml"
    command(name, [sys.executable, "-m", "pytest", *selection, f"--junitxml={path}"], ROOT / "backend")
    suites = ET.parse(path).getroot().findall("testsuite")
    counts = {
        key: sum(int(s.attrib.get(key, 0)) for s in suites)
        for key in ("tests", "failures", "errors", "skipped")
    }
    assert not counts["failures"] and not counts["errors"] and not counts["skipped"]
    counts["passed"] = counts["tests"]
    save(DOCS / f"{name}-counts.json", counts)
    return counts


def gates():
    require_protocol()
    assert read(DOCS / "phase3-analysis-complete.json")["status"] == "passed"
    backend = test_command("backend", [])
    evaluator = test_command("evaluator", ["-q", "tests/test_priority2_evaluation.py"])
    research = test_command(
        "priority2r",
        [
            "-q",
            "tests/test_priority2r_trace.py",
            "tests/test_priority2r_candidates.py",
            "tests/test_priority2r_summaries.py",
            "tests/test_priority2r_phase3.py",
        ],
    )
    command("backend-lint", [sys.executable, "-m", "ruff", "check", "."], ROOT / "backend")
    command("git-diff-check", ["git", "diff", "--check"], ROOT)
    save(
        DOCS / "phase3-regression-gates.json",
        {
            "status": "passed",
            "backend": backend,
            "evaluator": evaluator,
            "priority2r": research,
            "frontend": "Frozen Phase 1 typecheck/lint/build and 20 Playwright passes carried forward only with unchanged final source/config hashes",
            "tests_or_tolerances_weakened": False,
        },
    )


def finalize():
    require_protocol()
    for name in (
        "phase3-protected-hashes",
        "phase3-candidate-replay",
        "nstdb-complete",
        "phase3-analysis-complete",
        "phase3-regression-gates",
        "phase3-short-span-peak-equality",
    ):
        assert read(DOCS / f"{name}.json")["status"] == "passed"
    for name in ("final-backend-lint", "final-git-diff-check"):
        evidence = read(DOCS / "commands" / f"{name}.json")
        assert evidence["exit_code"] == 0
        assert digest(ROOT / evidence["log"]) == evidence["log_sha256"]
    decision = read(DOCS / "phase3-decision.json")
    assert decision["phase4_performed"] is False and decision["production_changed"] is False
    if not decision["candidate_locked"]:
        assert (DOCS / "phase3-return-to-development.json").is_file()
        assert not list(DOCS.glob("locked-*.json"))
    for start in ("replay-full-start", "replay-gaps-start", "nstdb-start"):
        for name, checksum in read(DOCS / f"{start}.json")["source_sha256"].items():
            assert digest(ROOT / name) == checksum
    source = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for p in sorted((ROOT / "backend/research/priority2r_phase3").glob("*.py"))
    }
    test = ROOT / "backend/tests/test_priority2r_phase3.py"
    source[test.relative_to(ROOT).as_posix()] = digest(test)
    save(
        DOCS / "phase3-reproducibility.json",
        {
            "source_sha256": source,
            "protocol_sha256": digest(DOCS / "phase3-lock-protocol.json"),
            "environment": "phase3-input-verification.json",
            "data_role": "Exposed development only",
            "readme": "phase3-report.md",
            "decision": decision["decision"],
            "candidate_code_changed": False,
            "production_code_changed": False,
        },
    )
    assert (DOCS / "phase3-report.md").is_file()
    inventory = [
        {"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "sha256": digest(path)}
        for folder in (DOCS, OUT)
        for path in sorted(folder.rglob("*"))
        if path.is_file() and path.name not in {"artifact-inventory.json", "phase3-verification.json"}
    ]
    save(DOCS / "artifact-inventory.json", inventory)
    save(
        DOCS / "phase3-verification.json",
        {
            "status": "passed",
            "completed_utc": datetime.now(UTC).isoformat(),
            "artifact_count": len(inventory),
            "artifact_inventory_sha256": digest(DOCS / "artifact-inventory.json"),
            "decision": decision["decision"],
            "regression_gates": read(DOCS / "phase3-regression-gates.json"),
            "prior_evidence_and_protected_systems_unchanged": True,
            "phase4_performed": False,
            "production_rollout": False,
            "new_remediation_performed": False,
        },
    )
    print(f"Phase 3 sealed: {len(inventory)} artifacts", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("gates", "finalize"))
    {"gates": gates, "finalize": finalize}[parser.parse_args().stage]()
