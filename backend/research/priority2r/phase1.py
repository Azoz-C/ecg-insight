"""Capture immutable provenance and verify Priority #2 without writing its evidence."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np

from app.models import ProcessingConfig
from app.processing.filters import filter_signal
from research.priority2 import verify as frozen_verify
from research.priority2.evaluation import boundary_distance, core, perturb, qualified, score
from research.priority2.prepare import CACHE, DOCS, OUTPUT, ROOT, architecture
from research.priority2.run import read_record

PHASE = ROOT / "docs/priority2r/phase1"
RESULTS = ROOT / "backend/research/results/priority2r/phase1"


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def immutable(path, data):
    """Never replace a previously captured result, including failed results."""
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(data, indent=2, allow_nan=False) + "\n"
    if path.exists():
        if read(path) != json.loads(encoded):
            raise ValueError(f"Existing immutable result differs: {path}")
    else:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded)


def checked_hashes():
    counts, mismatches = {}, []

    def check(path, expected, group):
        actual = digest(path) if path.is_file() else None
        counts[group] = counts.get(group, 0) + 1
        if actual != expected:
            mismatches.append(
                {
                    "path": path.relative_to(ROOT).as_posix(),
                    "group": group,
                    "expected": expected,
                    "actual": actual,
                }
            )

    for row in read(DOCS / "artifact-inventory.json"):
        check(ROOT / row["path"], row["sha256"], "artifact_inventory")
    reproducibility = read(DOCS / "reproducibility.json")
    for name, checksum in reproducibility["research_source_sha256"].items():
        check(ROOT / name, checksum, "research_sources")
    for database, item in read(DOCS / "dataset-manifest.json").items():
        check(ROOT / item["cache_origin"], item["archive_sha256"], "dataset_archives")
        for name, checksum in item["files_used_sha256"].items():
            check(CACHE / database / name, checksum, "dataset_files")
    for name, checksum in read(DOCS / "design-seal.json")["sha256"].items():
        check(DOCS / name, checksum, "design_seal")
    for name, key in (
        ("gap-manifest.json", "study_design_sha256"),
        ("dataset-manifest.json", "data_manifest_sha256"),
    ):
        check(DOCS / name, reproducibility[key], "repro_manifest")
    for name, checksum in read(DOCS / "architecture.json")["source_hashes"].items():
        if name != "backend/app/processing/pipeline.py":
            check(ROOT / name, checksum, "architecture_sources")
    for name, checksum in read(DOCS / "frozen-before.json").items():
        if name != "backend/app/processing/pipeline.py":
            check(ROOT / name, checksum, "protected_files")
    # This is the already documented Priority #2 import-order change, not a new exception.
    before = (OUTPUT / "pipeline-before-import-order.py").read_text()
    after = (ROOT / "backend/app/processing/pipeline.py").read_text()
    if not frozen_verify.import_order_only(before, after):
        mismatches.append({"path": "backend/app/processing/pipeline.py", "error": "AST changed"})
    result = {
        "counts": counts,
        "mismatches": mismatches,
        "documented_priority2_pipeline_import_reorder_verified": not mismatches,
        "artifact_inventory_sha256": digest(DOCS / "artifact-inventory.json"),
    }
    if mismatches:
        immutable(PHASE / "STOP-hash-discrepancy.json", result)
        raise AssertionError("STOP Phase 1: frozen Priority #2 checksum discrepancy")
    return result


def capture():
    if (PHASE / "phase1-freeze.json").exists():
        raise ValueError("Phase 1 already captured; do not recapture the starting state")
    status = subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    print("Verifying all recorded Priority #2 checksums", flush=True)
    hashes = checked_hashes()
    immutable(PHASE / "priority2-hash-verification.json", hashes)
    current = architecture()
    previous = read(DOCS / "architecture.json")
    for key in previous:
        if key != "source_hashes":
            assert current[key] == previous[key], f"Architecture drift: {key}"
    immutable(PHASE / "architecture.json", current)
    sources = {name: digest(ROOT / name) for name in read(DOCS / "frozen-before.json")}
    for name in read(DOCS / "reproducibility.json")["research_source_sha256"]:
        sources[name] = digest(ROOT / name)
    # Include all application sources/configuration, beyond the prior protected inventory.
    for folder, suffixes in (
        (ROOT / "backend/app", {".py"}),
        (ROOT / "frontend", {".ts", ".tsx", ".json", ".mjs"}),
    ):
        for path in folder.rglob("*"):
            if any(
                part in {"node_modules", ".next", "test-results", "playwright-report"}
                for part in path.relative_to(folder).parts
            ):
                continue
            if path.is_file() and path.suffix in suffixes:
                sources[path.relative_to(ROOT).as_posix()] = digest(path)
    immutable(PHASE / "source-hashes.json", sources)
    lock = read(ROOT / "frontend/package-lock.json")
    frontend = {
        name: lock["packages"][f"node_modules/{name}"]["version"]
        for name in ("next", "react", "typescript", "@playwright/test", "oxlint")
    }
    immutable(
        PHASE / "environment.json",
        {
            "python": sys.version,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "packages": {
                name: version(name)
                for name in ("numpy", "scipy", "wfdb", "pandas", "pytest", "ruff", "matplotlib", "pydantic")
            },
            "frontend_lock_versions": frontend,
            "node": subprocess.check_output(["node", "--version"], text=True).strip(),
            "npm": subprocess.check_output(["npm.cmd", "--version"], text=True).strip(),
        },
    )
    immutable(
        PHASE / "data-role-lock.json",
        {
            "development_only": [
                "existing Priority #2 MIT-BIH v1.0.0",
                "existing Priority #2 NSTDB",
                "frozen Priority #2 synthetic gaps and engineering signals",
                "new purely synthetic engineering signals",
            ],
            "dataset_manifest_sha256": digest(DOCS / "dataset-manifest.json"),
            "allowed_annotated_roots": [str(CACHE / db) for db in ("mitdb", "nstdb")],
            "prohibited": [
                "opening, downloading, inspecting or scoring another annotated ECG database",
                "searching other local folders for annotated ECG datasets",
                "describing these development data as unseen validation",
            ],
            "regression_tests": "Existing required product/research regression suites may run unchanged; no new dataset exploration.",
            "future_independent_validation": "quarantined; not opened or selected in Phases 1-2",
        },
    )
    immutable(
        PHASE / "protected-systems.json",
        {
            "source_hashes": "source-hashes.json",
            "all_listed_bytes_must_remain_identical": True,
            "model_sha256": {name: h for name, h in sources.items() if "/research/models/" in name},
            "frozen_evaluator": read(DOCS / "reproducibility.json")["research_source_sha256"],
            "protected": [
                "production filter/detector behavior",
                "Priority #1 validity and selection semantics",
                "quality models, labels, features, SQIs, thresholds, splits and calibration",
                "assistant provider/model configuration",
                "Priority #2 evidence and evaluator",
            ],
            "shared_source_changes_authorized_in_this_implementation": [],
        },
    )
    immutable(
        PHASE / "phase1-freeze.json",
        {
            "captured_utc": datetime.now(UTC).isoformat(),
            "head": head,
            "git_status_short": status,
            "dirty_worktree": bool(status),
            "status_note": "Pre-existing user/Priority #1/#2 work retained. priority2r paths are new freeze tooling.",
            "priority2_decision": read(DOCS / "decision.json"),
            "priority2_artifact_inventory_sha256": hashes["artifact_inventory_sha256"],
            "priority2_artifact_hashes": "../../priority2/artifact-inventory.json",
            "expected_regression_counts": {"backend": 341, "evaluator": 38, "playwright": 20},
            "phase1_complete": "Only after existing-verification, sentinels and regression-gates pass",
            "authorization": "Phases 1 and 2 only; no candidate lock, independent validation or rollout",
            "freeze_package_sha256": {p.name: digest(p) for p in PHASE.glob("*.json")},
        },
    )
    print("Starting state captured with zero hash discrepancies", flush=True)


def verify_existing():
    assert (PHASE / "phase1-freeze.json").exists()
    original = frozen_verify.write_json

    def redirected(path, data):
        assert path.parent == DOCS
        assert path.name in {
            "frozen-verification.json",
            "failure-reproduction.json",
            "research-verification.json",
        }
        immutable(PHASE / "existing-verification" / path.name, data)

    # The existing verifier is unchanged. Only its three output writes are redirected;
    # every input and scientific assertion still uses the frozen Priority #2 path.
    frozen_verify.write_json = redirected
    try:
        result = frozen_verify.verify_results()
    finally:
        frozen_verify.write_json = original
    print(json.dumps(result), flush=True)


def sentinels():
    assert (PHASE / "phase1-freeze.json").exists()
    data, refs, _, flutter = read_record("mitdb", "104")
    stages, peaks, _ = core(data.p_signal[:, 0], data.fs)
    metrics, _, _, eligible = score(refs, peaks, data.fs, [(0, data.sig_len)], flutter)
    baseline_reference_count = len(eligible)
    assert baseline_reference_count == 2229
    assert [metrics[k] for k in ("tp", "fp", "fn")] == [1230, 2, 999]
    with np.load(OUTPUT / "baseline/104-0.npz") as old:
        np.testing.assert_array_equal(stages["filtered"], old["filtered"])
        np.testing.assert_array_equal(peaks, old["peaks"])
    cases = [c for c in read(DOCS / "gap-manifest.json") if c["family"] == "distance_sweep"]
    # Predeclared deterministic filter subset: first/last distance-sweep case per record/channel.
    groups = {}
    for case in cases:
        groups.setdefault((case["record"], case["channel"]), []).append(case)
    counts = {"processable_references_under_250ms": 0, "full_record_matched": 0, "qualified_matched": 0}
    filters, repeats = [], []
    for (record, channel), group in groups.items():
        data, refs, _, flutter = read_record("mitdb", record)
        fs, raw = data.fs, data.p_signal[:, channel]
        base_stages, base_peaks, _ = core(raw, fs)
        _, base_matches, _, _ = score(refs, base_peaks, fs, [(0, len(raw))], flutter)
        for case in group:
            changed, validity = perturb(
                raw,
                fs,
                case["gaps"],
                case["state"],
                case["source_state"],
                case["production_reachable"],
                str(channel),
            )
            q, values = qualified(changed, fs, validity)
            actual_peaks = np.array([beat.sample for beat in q.beats], dtype=int)
            spans = [(s.start, s.end) for s in q.spans if s.status == "complete"]
            result, matches, _, eligible = score(refs, actual_peaks, fs, spans, flutter)
            distance = boundary_distance(refs, case["gaps"])
            selected = [i for i in eligible if distance[i] / fs < 0.25]
            counts["processable_references_under_250ms"] += len(selected)
            counts["full_record_matched"] += sum(i in base_matches for i in selected)
            counts["qualified_matched"] += sum(i in matches for i in selected)
            old = read(OUTPUT / "gaps" / f"{case['case_id']}.json")
            assert all(result[k] == old[k] for k in ("tp", "fp", "fn"))
            assert hashlib.sha256(values.tobytes()).hexdigest() == old["filtered_sha256"]
            assert hashlib.sha256(actual_peaks.tobytes()).hexdigest() == old["peaks_sha256"]
            repeats.append(case["case_id"])
            if case in (group[0], group[-1]):
                with np.load(OUTPUT / "gaps" / f"{case['case_id']}-filter-errors.npz") as stored:
                    ix = stored["sample"]
                    delta = values[ix] - base_stages["filtered"][ix]
                    np.testing.assert_array_equal(delta, stored["signed_difference"])
                    np.testing.assert_array_equal(np.abs(delta), stored["absolute_difference"])
                    np.testing.assert_array_equal(
                        boundary_distance(ix, case["gaps"]), stored["distance_samples"]
                    )
                    filters.append({"case_id": case["case_id"], "samples": len(ix), "exact_equal": True})
        print(f"Sentinels reproduced: {record}/{channel}", flush=True)
    assert list(counts.values()) == [200, 190, 0]
    short = []
    # Numerical filter support, not a minimum useful scientific ECG duration.
    for length in (1, 9, 15, 27, 28, 90, 180):
        raw = np.sin(np.arange(length) * 0.17)
        try:
            output, _ = filter_signal(raw, 360, ProcessingConfig())
            assert np.isfinite(output["filtered"]).all()
            processable, reason = True, None
        except ValueError as exc:
            assert "padlen" in str(exc)
            processable, reason = False, "insufficient_filter_context"
        assert processable == (length >= 28)
        short.append(
            {
                "samples": length,
                "observed": True,
                "numerically_processable": processable,
                "reason": reason,
                "scientifically_useful_context": "not established",
            }
        )
    immutable(
        PHASE / "baseline-sentinels.json",
        {
            "status": "passed",
            "baseline_104_channel0": {"references": baseline_reference_count, **metrics},
            "gap_boundary": counts,
            "exact_waveform_and_peak_repeats": repeats,
            "filter_subset_rule": "first and last frozen distance_sweep case per record/channel in manifest order",
            "filter_errors": filters,
            "short_span_filter_support": short,
            "tolerance": "Exact equality; unchanged frozen score/matching rules",
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("capture", "verify", "sentinels"))
    args = parser.parse_args()
    {"capture": capture, "verify": verify_existing, "sentinels": sentinels}[args.stage]()
