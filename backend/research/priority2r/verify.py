"""Independent reconciliation of retained research evidence and frozen comparators."""

import argparse
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from research.priority2r.data import frozen_score, read_known_record
from research.priority2r.experiments import array_hash
from research.priority2r.io import DOCS, RESULTS, plain
from research.priority2r.phase1 import OUTPUT, PHASE, ROOT, checked_hashes, digest, immutable, read
from research.priority2r.trace import CONFIGS

STAGES = {
    "matched",
    "no_nearby_candidate",
    "candidate_distance_suppression",
    "below_threshold",
    "refinement_displacement",
    "endpoint_rejection",
    "refined_peak_competition",
    "returned_outside_tolerance",
    "one_to_one_conflict",
    "other_traced_or_unresolved",
    "gap_excluded",
    "observed_unprocessable",
    "flutter_excluded",
}


def protected():
    evidence = checked_hashes()
    sources = read(PHASE / "source-hashes.json")
    for name, checksum in sources.items():
        assert digest(ROOT / name) == checksum, f"Protected source drift: {name}"
    models = read(PHASE / "protected-systems.json")["model_sha256"]
    for name, checksum in models.items():
        assert digest(ROOT / name) == checksum, f"Protected model drift: {name}"
    for name, checksum in read(PHASE / "phase1-verification.json")["evidence"].items():
        assert digest(PHASE / name) == checksum, f"Phase 1 evidence drift: {name}"
    for stage in ("full", "gaps"):
        start = read(DOCS / f"{stage}-ablations-start.json")
        for name, checksum in start["source_sha256"].items():
            assert digest(ROOT / name) == checksum, f"Experimental source drift: {name}"
    if (DOCS / "candidate-registry.json").exists():
        for name, checksum in read(DOCS / "candidate-registry.json")["source_sha256"].items():
            assert digest(ROOT / name) == checksum, f"Registered candidate source drift: {name}"
    immutable(
        DOCS / "protected-hash-verification.json",
        {
            "status": "passed",
            "phase1_source_files": len(sources),
            "model_files": len(models),
            "priority2": evidence,
            "shared_source_edits": [],
            "production_default_changed": False,
            "phase1_evidence_unchanged": True,
        },
    )
    print("Protected production, models, evaluator, Phase 1 and Priority 2 hashes passed", flush=True)


def reconcile(stage):
    expected = 96 if stage == "full" else 592
    assert read(DOCS / f"{stage}-ablations-complete.json")["cases"] == expected
    folders = sorted((RESULTS / "experiments" / stage).glob("*/complete.json"))
    assert len(folders) == expected
    counts = {"cases": 0, "variants": 0, "reference_rows": 0, "detection_rows": 0, "traces": 0}
    cache, arrays = {}, {}
    for completion in folders:
        folder = completion.parent
        done = read(completion)
        baseline = read(folder / "baseline.json")
        record = str(baseline["summary"]["record"])
        channel = baseline["summary"]["channel"]
        if record not in cache:
            _, refs, symbols, flutter = read_known_record("mitdb", record)
            cache[record] = refs, symbols, flutter
        refs, symbols, flutter = cache[record]
        key = (record, channel)
        if stage == "gaps" and key not in arrays:
            # Keep only the current group: no waveform from another data source is opened.
            arrays.clear()
            with np.load(RESULTS / "baseline" / f"{record}-{channel}-arrays.npz") as archive:
                arrays[key] = {
                    name: archive[name]
                    for name in ("display_filtered", "qrs", "gradient", "squared_gradient", "energy")
                }
        baseline_rows = pd.read_csv(folder / "baseline-references.csv.gz")
        old = read(OUTPUT / "gaps" / f"{folder.name}.json") if stage == "gaps" else None
        if old:
            assert done["frozen_default_exact"]
            assert baseline["peaks_sha256"] == old["peaks_sha256"]
            assert all(baseline["summary"][k] == old[k] for k in ("tp", "fp", "fn"))
        for summary in done["summaries"]:
            name = summary["variant"]
            meta = read(folder / f"{name}.json")
            assert meta["summary"] == summary
            ref_file, det_file = folder / f"{name}-references.csv.gz", folder / f"{name}-detections.csv.gz"
            assert digest(ref_file) == meta["reference_file_sha256"]
            assert digest(det_file) == meta["detection_file_sha256"]
            r, d = pd.read_csv(ref_file), pd.read_csv(det_file)
            for col in (
                "reference_index",
                "sample",
                "symbol",
                "evaluable",
                "observed",
                "processable",
                "excluded",
                "flutter_excluded",
                "span_id",
            ):
                pd.testing.assert_series_equal(r[col], baseline_rows[col])
            np.testing.assert_array_equal(r["sample"], refs)
            np.testing.assert_array_equal(r.symbol, symbols)
            assert set(r.stage).issubset(STAGES)
            assert not (
                r.evaluable & r.stage.isin({"gap_excluded", "observed_unprocessable", "flutter_excluded"})
            ).any()
            assert np.array_equal(r.stage == "matched", r.matched)
            traces = meta["traces"]
            assert len(traces) == len(baseline["traces"])
            peaks = np.array([p for tr in traces for p in tr["final_original"]], dtype=int)
            assert array_hash(peaks) == meta["peaks_sha256"]
            np.testing.assert_array_equal(peaks, d["sample"])
            spans = [(tr["start"], tr["end"]) for tr in traces]
            values, matches, false_indices, eligible = frozen_score(refs, peaks, 360, spans, flutter)
            for metric, value in values.items():
                assert value == summary[metric], (folder.name, name, metric)
            assert eligible == set(r.loc[r.evaluable, "reference_index"])
            assert matches == dict(
                zip(r.loc[r.matched, "reference_index"], r.loc[r.matched, "offset_samples"], strict=True)
            )
            assert set(false_indices) == set(np.flatnonzero(d.false_positive.to_numpy()))
            assert summary["lost_matches"] == int((r.evaluable & r.frozen_matched & ~r.matched).sum())
            assert summary["gained_matches"] == int((r.evaluable & ~r.frozen_matched & r.matched).sum())
            for tr, frozen in zip(traces, baseline["traces"], strict=True):
                a, b = tr["start"], tr["end"]
                assert (a, b) == (frozen["start"], frozen["end"])
                assert tr["final_original"] == [a + p for p in tr["final_local"]]
                assert all(0 <= p < b - a for p in tr["final_local"])
                assert all(x < y for x, y in zip(tr["final_local"], tr["final_local"][1:], strict=False))
                assert tr["diagnostic_oracle"] == name.startswith("oracle_")
                if name in CONFIGS:
                    assert tr["config"] == CONFIGS[name].to_dict()
                    same = {"display_filtered", "qrs", "gradient", "squared_gradient", "energy"}
                    if name != "global_threshold_origin":
                        same.add("thresholds")
                    if name not in {"global_threshold_origin", "candidate_distance_off"}:
                        same.add("chosen")
                    for array in same & set(frozen["array_sha256"]):
                        assert tr["array_sha256"][array] == frozen["array_sha256"][array]
                    if stage == "full" and name == "global_threshold_origin":
                        assert tr["final_original"] == frozen["final_original"]
                else:
                    assert meta["oracle_warning"] == "DIAGNOSTIC ORACLE — NOT A DEPLOYABLE CANDIDATE"
                    replaced = ["display_filtered"]
                    if name in {"oracle_qrs", "oracle_features"}:
                        replaced.append("qrs")
                    if name == "oracle_features":
                        replaced.extend(("gradient", "squared_gradient", "energy"))
                    for array in replaced:
                        assert tr["array_sha256"][array] == array_hash(arrays[key][array][a:b])
                previous = a
                for block in tr["blocks"]:
                    assert block["start_original"] == previous
                    assert a <= block["support_start_original"] < block["support_end_original"] <= b
                    previous = block["end_original"]
                    if name == "global_threshold_origin":
                        assert block["anchor_original"] % (8 * 360) == 0
                assert previous == b or not tr["blocks"]
            counts["variants"] += 1
            counts["reference_rows"] += len(r)
            counts["detection_rows"] += len(d)
            counts["traces"] += len(traces)
        counts["cases"] += 1
        if counts["cases"] % 16 == 0:
            print(f"Reconciled {stage}: {counts['cases']}/{expected}", flush=True)
    assert counts["variants"] == expected * (6 if stage == "full" else 9)
    immutable(
        DOCS / f"{stage}-reconciliation.json",
        {
            "status": "passed",
            **counts,
            "frozen_comparator_rescored": True,
            "single_mechanism_upstream_hash_identity": True,
            "oracle_substitutions_exact": True,
            "same_reference_denominators": True,
            "coordinates_and_threshold_support_verified": True,
        },
    )


def command(name, args, cwd):
    folder = RESULTS / "verification"
    folder.mkdir(parents=True, exist_ok=True)
    logfile = folder / f"{name}.log"
    start = time.perf_counter()
    with logfile.open("x", encoding="utf-8") as stream:
        result = subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, check=False)
    item = {
        "command": args,
        "cwd": str(cwd),
        "exit_code": result.returncode,
        "seconds": time.perf_counter() - start,
        "log": logfile.relative_to(ROOT).as_posix(),
        "log_sha256": digest(logfile),
    }
    immutable(DOCS / "commands" / f"{name}.json", item)
    print(f"{name}: exit {result.returncode}", flush=True)
    if result.returncode:
        print(logfile.read_text(encoding="utf-8")[-14000:], flush=True)
        raise AssertionError(f"Required gate failed: {name}")
    return item


def gates():
    junit = RESULTS / "verification/backend.xml"
    command("backend", [sys.executable, "-m", "pytest", f"--junitxml={junit}"], ROOT / "backend")
    suites = ET.parse(junit).getroot().findall("testsuite")
    counts = {
        k: sum(int(s.attrib.get(k, 0)) for s in suites) for k in ("tests", "failures", "errors", "skipped")
    }
    counts["passed"] = counts["tests"] - sum(counts[k] for k in ("failures", "errors", "skipped"))
    assert counts["passed"] >= 392 and counts["failures"] == counts["errors"] == counts["skipped"] == 0
    immutable(DOCS / "backend-counts.json", counts)
    command("backend-lint", [sys.executable, "-m", "ruff", "check", "."], ROOT / "backend")
    command("git-diff-check", ["git", "diff", "--check"], ROOT)


def finalize():
    protected()
    for name in (
        "full-reconciliation",
        "gaps-reconciliation",
        "full-summary-complete",
        "gap-summary-complete",
    ):
        assert read(DOCS / f"{name}.json")["status"] == "passed"
    assert read(DOCS / "candidate-registry.json")["candidate_lock"] is False
    assert read(DOCS / "candidate-comparison-verification.json")["status"] == "passed"
    assert read(DOCS / "raw-replay-verification.json")["status"] == "passed"
    assert read(DOCS / "distant-origin-evidence.json")["status"] == "passed"
    expected = [
        "phase2-plan.json",
        "trace-schema.json",
        "failure-attribution.json",
        "failure-attribution-summary.csv",
        "endpoint-ablation.csv",
        "threshold-origin-ablation.csv",
        "filter-oracle-analysis.csv",
        "separation-analysis.csv",
        "refinement-analysis.csv",
        "record104-analysis.json",
        "candidate-registry.json",
        "candidate-development-results.csv",
        "candidate-gap-results.csv",
        "candidate-symbol-results.csv",
        "candidate-record-results.csv",
    ]
    assert all((DOCS / path).is_file() for path in expected)
    for gate in ("backend", "backend-lint", "git-diff-check"):
        assert read(DOCS / "commands" / f"{gate}.json")["exit_code"] == 0
    source = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for directory, pattern in (
            (ROOT / "backend/research/priority2r", "*.py"),
            (ROOT / "backend/tests", "test_priority2r*.py"),
        )
        for p in directory.glob(pattern)
    }
    immutable(
        DOCS / "phase2-reproducibility.json",
        {
            "data_role": "Exposed development only",
            "frozen_environment": "../phase1/environment.json",
            "source_sha256": source,
            "plan_sha256": digest(DOCS / "phase2-plan.json"),
            "comparator_sha256": digest(ROOT / "backend/research/priority2/evaluation.py"),
            "phase1_freeze_sha256": digest(PHASE / "phase1-freeze.json"),
            "determinism": "Exact comparisons; no random seeds, parameter search or reference-dependent inference",
            "regeneration": "README.md documents module order; existing immutable outputs must not be overwritten",
            "quarantine": "No new annotated ECG database opened, downloaded, scored or searched; old authorized regression suite unchanged",
            "candidate_lock": False,
            "independent_validation": False,
            "production_rollout": False,
        },
    )
    inventory = [
        {"path": p.relative_to(ROOT).as_posix(), "bytes": p.stat().st_size, "sha256": digest(p)}
        for folder in (RESULTS, DOCS)
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.name not in {"artifact-inventory.json", "phase2-verification.json"}
    ]
    report = ROOT / "docs/priority2r/README.md"
    assert report.is_file()
    inventory.append(
        {
            "path": report.relative_to(ROOT).as_posix(),
            "bytes": report.stat().st_size,
            "sha256": digest(report),
        }
    )
    immutable(DOCS / "artifact-inventory.json", inventory)
    immutable(
        DOCS / "phase2-verification.json",
        plain(
            {
                "status": "passed",
                "completed_utc": datetime.now(UTC).isoformat(),
                "phase2_complete": True,
                "artifact_count": len(inventory),
                "artifact_inventory_sha256": digest(DOCS / "artifact-inventory.json"),
                "backend": read(DOCS / "backend-counts.json"),
                "phase1_frontend_gates": "20 Playwright + typecheck/lint/build passed; all frontend source/config bytes unchanged at final hash check",
                "protected_hashes": read(DOCS / "protected-hash-verification.json"),
                "full_reconciliation": read(DOCS / "full-reconciliation.json"),
                "gap_reconciliation": read(DOCS / "gaps-reconciliation.json"),
                "candidate_lock": False,
                "independent_validation": False,
                "production_behavior_frozen": True,
            }
        ),
    )
    print(f"Phase 2 verified; {len(inventory)} retained artifacts", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("protected", "full", "gaps", "gates", "finalize"))
    argument = parser.parse_args().stage
    {
        "protected": protected,
        "full": lambda: reconcile("full"),
        "gaps": lambda: reconcile("gaps"),
        "gates": gates,
        "finalize": finalize,
    }[argument]()
