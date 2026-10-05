"""Run required regression commands, retaining exact output outside frozen evidence."""

import argparse
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from research.priority2r.phase1 import PHASE, RESULTS, ROOT, checked_hashes, digest, immutable, read


def run(name, argv, cwd, env=None):
    RESULTS.mkdir(parents=True, exist_ok=True)
    log = RESULTS / f"{name}.log"
    if log.exists():
        raise ValueError(f"Prior command output exists: {log}; preserve it")
    print(f"Running {name}", flush=True)
    start = time.perf_counter()
    with log.open("x", encoding="utf-8") as stream:
        result = subprocess.run(argv, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT, check=False)
    item = {
        "command": argv,
        "cwd": str(cwd),
        "exit_code": result.returncode,
        "seconds": time.perf_counter() - start,
        "log": log.relative_to(ROOT).as_posix(),
        "log_sha256": digest(log),
    }
    immutable(PHASE / "commands" / f"{name}.json", item)
    print(f"{name}: exit {result.returncode}; {item['seconds']:.2f}s", flush=True)
    if result.returncode:
        print(log.read_text(encoding="utf-8")[-14000:], flush=True)
        raise RuntimeError(f"Required regression failed: {name}")
    return item


def backend():
    for name, selection in (("backend", []), ("evaluator", ["tests/test_priority2_evaluation.py"])):
        junit = RESULTS / f"{name}.xml"
        run(name, [sys.executable, "-m", "pytest", *selection, f"--junitxml={junit}"], ROOT / "backend")
        suites = ET.parse(junit).getroot().findall("testsuite")
        counts = {
            key: sum(int(s.attrib.get(key, 0)) for s in suites)
            for key in ("tests", "failures", "errors", "skipped")
        }
        counts["passed"] = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
        assert counts["passed"] == {"backend": 341, "evaluator": 38}[name]
        immutable(PHASE / f"{name}-counts.json", counts)
    run("backend-lint", [sys.executable, "-m", "ruff", "check", "."], ROOT / "backend")


def frontend():
    for name in ("typecheck", "lint", "build"):
        env = {**os.environ, "API_INTERNAL_URL": "http://127.0.0.1:8011"}
        run(f"frontend-{name}", ["npm.cmd", "run", name], ROOT / "frontend", env)


def e2e():
    report = RESULTS / "playwright.json"
    env = {
        **os.environ,
        "E2E_BASE_URL": "http://127.0.0.1:3011",
        "STEP8_E2E_DATA_DIR": str(ROOT / "backend/data/priority2r-e2e"),
        "PLAYWRIGHT_JSON_OUTPUT_FILE": str(report),
    }
    run("playwright", ["npx.cmd", "playwright", "test", "--reporter=list,json"], ROOT / "frontend", env)
    stats = read(report)["stats"]
    assert stats["expected"] == 20 and stats["unexpected"] == stats["flaky"] == stats["skipped"] == 0
    immutable(PHASE / "playwright-counts.json", stats)


def finalize():
    print("Rechecking frozen Priority #2 hashes after all Phase 1 work", flush=True)
    immutable(PHASE / "priority2-end-freeze-verification.json", checked_hashes())
    run("git-diff-check", ["git", "diff", "--check"], ROOT)
    commands = {
        name: read(PHASE / "commands" / f"{name}.json")
        for name in (
            "backend",
            "evaluator",
            "backend-lint",
            "frontend-typecheck",
            "frontend-lint",
            "frontend-build",
            "playwright",
            "git-diff-check",
        )
    }
    assert all(item["exit_code"] == 0 for item in commands.values())
    assert read(PHASE / "existing-verification/research-verification.json")["status"] == "passed"
    assert read(PHASE / "baseline-sentinels.json")["status"] == "passed"
    for name, checksum in read(PHASE / "source-hashes.json").items():
        assert digest(ROOT / name) == checksum, f"Protected source drift: {name}"
    immutable(
        PHASE / "regression-gates.json",
        {
            "status": "passed",
            "backend": read(PHASE / "backend-counts.json"),
            "evaluator": read(PHASE / "evaluator-counts.json"),
            "playwright": read(PHASE / "playwright-counts.json"),
            "commands": commands,
            "protected_sources_unchanged": True,
        },
    )
    immutable(
        PHASE / "phase1-verification.json",
        {
            "status": "passed",
            "phase1_complete": True,
            "phase2_may_begin": True,
            "evidence": {p.relative_to(PHASE).as_posix(): digest(p) for p in PHASE.rglob("*.json")},
            "freeze_tools": {
                p.relative_to(ROOT).as_posix(): digest(p)
                for p in (ROOT / "backend/research/priority2r").glob("*.py")
            },
        },
    )
    print("Phase 1 complete; baseline, sentinels and all regression gates passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("backend", "frontend", "e2e", "finalize"))
    args = parser.parse_args()
    {"backend": backend, "frontend": frontend, "e2e": e2e, "finalize": finalize}[args.stage]()
