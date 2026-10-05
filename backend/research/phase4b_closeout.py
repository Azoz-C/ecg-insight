"""Close Phase 4B evidence after the single run, without detector re-execution."""
from __future__ import annotations

import json
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import scipy
import wfdb

from research.phase4b_analysis import BASE, classify, read, write
from research.validation_v3.contract import ROOT, digest, file_hash, session_identity, verify_package
from research.validation_v3.statistics import bootstrap


def main():
    backend = ROOT / "backend"
    checks = {}
    commands = {
        "pytest": [sys.executable, "-m", "pytest", "-q", "--junitxml=" + str(BASE / "phase4b-regression.xml")],
        "ruff": [sys.executable, "-m", "ruff", "check", "."],
        "compileall": [sys.executable, "-m", "compileall", "-q", "app", "research", "tests"],
        "git_diff_check": ["git", "diff", "--check"],
    }
    for name, command in commands.items():
        print("Checking", name, flush=True)
        log = BASE / ("phase4b-" + name + ".log")
        with log.open("x", encoding="utf-8") as stream:
            result = subprocess.run(command, cwd=backend, stdout=stream, stderr=subprocess.STDOUT, check=False)
        checks[name] = {"command": command, "exit_code": result.returncode, "log_sha256": file_hash(log)}
    suite = ET.parse(BASE / "phase4b-regression.xml").getroot().find("testsuite")
    checks["full_backend"] = suite.attrib
    gates_pass = all(checks[k]["exit_code"] == 0 for k in commands) and all(int(suite.attrib[k]) == 0 for k in ("errors", "failures", "skipped"))
    checks["status"] = "PASS" if gates_pass else "FAIL"
    write("phase4b-regression-gates.json", checks)
    package = read(BASE.parent / "phase4r3/phase4r3-package-candidate-final.json")
    protocol = read(BASE / "phase4b-validation-protocol.json")
    descriptor = read(BASE / "phase4b-svdb-descriptor.json")
    lock = read(BASE.parent / "phase4r3/phase4r3-execution-lock.json")
    protected_error = None
    try:
        verify_package(package)
        assert package == lock["package"]
        assert digest({k: v for k, v in lock.items() if k != "lock_sha256"}) == lock["lock_sha256"]
        environment = {"python": platform.python_version(), "platform": platform.platform(),
                       "numpy": np.__version__, "scipy": scipy.__version__, "wfdb": wfdb.__version__}
        assert environment == package["environment"]
        before = read(BASE / "phase4b-pre-execution-integrity.json")
        assert file_hash(backend / "research/phase4b_analysis.py") == before["phase4b_reporting_sha256"]
        assert file_hash(backend / "research/phase4b_execute.py") == before["phase4b_orchestration_sha256"]
        assert digest(protocol) == read(BASE / "phase4b-protocol-seal.json")["protocol_canonical_sha256"]
        assert file_hash(BASE / "phase4b-validation-protocol.json") == read(BASE / "phase4b-protocol-seal.json")["protocol_file_sha256"]
    except (AssertionError, ValueError, OSError) as exc:
        protected_error = repr(exc)
    write("phase4b-protected-hashes.json", {"status": "PASS" if protected_error is None else "FAIL",
          "error": protected_error, "candidate_configuration_sha256": package["candidate_configuration_sha256"],
          "xqrs_sha256": package["xqrs_sha256"], "evaluator_sha256": package["evaluator_sha256"],
          "package_identity": package["package_identity"], "execution_lock_sha256": lock["lock_sha256"],
          "resource_policy_sha256": digest(package["resource_policy"]),
          "actual_source_hashes": {p: file_hash(ROOT / p) for p in package["source_hashes"]}})
    session = session_identity(package, protocol, descriptor)
    original_bootstrap = read(BASE / "phase4b-bootstrap-results.json")
    accounting = read(BASE / "phase4b-failure-accounting.json")
    reproducible = session == read(BASE / "phase4b-session-identity.json")
    if not accounting["unavailable_rows"]:
        repeated = bootstrap(read(BASE / "phase4b-cluster-results.json"), digest(protocol))
        reproducible = reproducible and repeated == original_bootstrap
    write("phase4b-reproducibility.json", {"status": "PASS" if reproducible else "FAIL",
          "session": session, "bootstrap_exact_repeat": reproducible if not accounting["unavailable_rows"] else None,
          "detector_rerun": False, "verification": "Session recomputation and exact 10000-replicate bootstrap recomputation from persisted cluster counts; no signal processing rerun",
          "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
          "reporting_source_sha256": file_hash(backend / "research/phase4b_analysis.py"),
          "closeout_source_sha256": file_hash(Path(__file__))})
    invalid = bool(accounting["integrity_failures"]) or not gates_pass or protected_error is not None or not reproducible
    classification, next_state = classify(original_bootstrap, bool(accounting["unavailable_rows"]), invalid)
    boundary = read(BASE / "phase4b-boundary-challenge.json")
    decision = {"classification": classification, "next_state": next_state,
                "utc": datetime.now(UTC).isoformat(), "boundary_classification": boundary["classification"],
                "estimates": original_bootstrap.get("estimate"), "session": session,
                "lineage_limitation": protocol["lineage_qualifier"], "no_production_change": True,
                "no_priority3": True, "no_additional_dataset": True}
    write("phase4b-decision.json", decision)
    report(decision, checks, package, accounting, boundary)
    artifacts = {str(p.relative_to(BASE)): file_hash(p) for p in BASE.iterdir() if p.is_file() and p.name.startswith("phase4b-")}
    write("phase4b-final-artifact-hashes.json", artifacts)
    print(json.dumps(decision, indent=2), flush=True)


def report(decision, checks, package, accounting, boundary):
    comparison = read(BASE / "phase4b-comparisons.json")
    resources = read(BASE / "phase4b-resource-summary.json")
    changes = read(BASE / "phase4b-changed-decision-audit.json")
    clusters = read(BASE / "phase4b-cluster-results.json")
    fps = read(BASE / "phase4b-false-positive-analysis.json")
    natural = read(BASE / "phase4b-natural-start.json")
    delta_se = [v["c03"]["sensitivity"] - v["current"]["sensitivity"] for v in clusters.values() if v["c03"]["sensitivity"] is not None and v["current"]["sensitivity"] is not None]
    lines = ["# Priority #2R — Phase 4B final one-shot external validation", "", "**" + decision["classification"] + "**", "", "Next state: `" + decision["next_state"] + "`", "",
             "## Scope and execution", "",
             "Official SVDB v1.0.0: 78 half-hour records, 156 stored ECG channels, native 128 Hz. All records follow official RECORDS order. Each header, waveform and atr annotation file was verified against official SHA-256 checksums. No resampling, amplitude normalization, favorable-channel selection, candidate changes or second validation execution were performed. Selective trace replay is an existing, unchanged part of the locked worker and checks exact internal output equality.", "",
             "Sources: [official distribution](https://physionet.org/content/svdb/1.0.0/), [official annotator description](https://physionet.org/files/svdb/1.0.0/ANNOTATORS), [WFDB units convention](https://physionet.org/physiotools/wag/header-5.htm). The headers specify gain 200 ADC units per physical unit and omit units; documented WFDB semantics and installed reader default establish mV. No waveform-derived calibration was used.", "",
             "No authoritative patient mapping was supplied in the official listing or headers. The 10,000-replicate percentile bootstrap resamples records, keeping both channels together. Unknown repeated-subject correlation cannot be excluded. The deterministic seed derives from the sealed protocol hash.", "",
             "## Primary evidence", "", "All deltas below are C03 minus current; intervals use whole-record resampling. Percentages and percentage-point deltas must not be confused.", "",
             "| Endpoint | Delta (percentage points) | 95% CI (percentage points) |", "|---|---:|---:|"]
    for key, val in (decision["estimates"] or {}).items():
        ci = val["ci95"]
        lines.append(f"| {key} | {val['delta'] * 100 if val['delta'] is not None else 'unavailable'} | {[x * 100 if x is not None else None for x in ci]} |")
    lines += ["", "| Algorithm | TP | FP | FN | Sensitivity | PPV | F1 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for algo, row in comparison["pooled"].items():
        lines.append(f"| {algo} | {row['tp']} | {row['fp']} | {row['fn']} | {row['sensitivity']} | {row['ppv']} | {row['f1']} |")
    lines += ["", "Pooled event metrics are descriptive; beats and channels were not treated as independent statistical observations.", "", "## Heterogeneity and false positives", "",
              f"Record-level sensitivity changes: {sum(x > 0 for x in delta_se)} improved, {sum(x < 0 for x in delta_se)} declined, {sum(x == 0 for x in delta_se)} unchanged. Range: {min(delta_se, default=0):.6f} to {max(delta_se, default=0):.6f}. Full record and channel results are persisted separately.", "",
              f"C03 minus current FP: {fps['delta_fp_c03_current']}. The PPV endpoint is reported directly, regardless of F1.", "",
              "| Algorithm | First 10 s FP | Remainder FP | Backsearch FP |", "|---|---:|---:|---:|"]
    for algo in ("current", "c03", "faithful"):
        rows = [r for r in fps["rows"] if r["algorithm"] == algo]
        back = sum(r["backsearch_fp"] for r in rows) if algo != "current" else "not exposed"
        lines.append(f"| {algo} | {sum(r['early_first_10s'] for r in rows)} | {sum(r['remainder'] for r in rows)} | {back} |")
    lines += ["", "The false-positive artifact retains record, cluster, channel, initialization, normal/backsearch pathway and FP sample coordinates. No reference beat class was assigned to false positives.", "", "## Mechanism and record starts", "",
              "**" + boundary["classification"] + "**", "", "Boundary target recovery counts: `" + json.dumps(boundary["target_counts"]) + "`.", "",
              "The predeclared target/span construction and fresh detector states were unchanged. Changed-decision rows retain previous-QRS, refractory, threshold, initialization and TP/FP/FN lineage. Exact output-difference coverage is checked against the streamed audit.", "",
              "Lineage summary: `" + json.dumps(changes["lineage_counts"]) + "`.", "",
              "Natural-start results use only persisted detections and the frozen evaluator; they do not rerun detectors or define a new production guard.", "",
              "| Window | Algorithm | TP | FP | FN |", "|---|---|---:|---:|---:|"]
    for seconds in (1, 5, 10):
        for algo in ("current", "c03", "faithful"):
            selected = [r["score"]["metrics"] for r in natural if r["seconds"] == seconds and r["algorithm"] == algo]
            vals = [sum(x[k] for x in selected) for k in ("tp", "fp", "fn")]
            lines.append(f"| {seconds} s | {algo} | {vals[0]} | {vals[1]} | {vals[2]} |")
    lines += ["", "## Accounting, resources and integrity", "",
              f"Intended/accounted: {accounting['records_intended']} records; {accounting['record_channels_accounted']}/{accounting['record_channels_intended']} channels. Algorithm statuses: `{json.dumps(accounting['processing_statuses'])}`. Unavailable algorithm rows: {len(accounting['unavailable_rows'])}. Integrity failures: `{json.dumps(accounting['integrity_failures'])}`.", "",
              "Excluded annotation symbols (counted once per record): `" + json.dumps(accounting["excluded_annotation_symbols_counted_once_per_record"]) + "`. Included-symbol support/sensitivity and signed/absolute timing are separate artifacts. Timing is agreement with reference QRS annotations, not anatomical R-peak accuracy.", "",
              f"Resource limits pass: {resources['limits_pass']}. Samples: {resources['samples']}. Peak parent RSS: {resources['maxima']['parent_rss_bytes']} bytes. Peak worker RSS: {resources['maxima']['worker_rss_bytes']} bytes. Minimum available memory: {resources['minima']['available_system_bytes']} bytes. The 512 MiB parent reserve, 522,420,224-byte worker budget, 8 GiB start gate, 6 GiB stop floor and 0.5-second sampler were unchanged. Fresh child per record; one active worker.", "",
              "Locked telemetry includes parent handles/Python-thread counts; auxiliary OS telemetry records parent and worker descendant handles and OS threads. Runtime differences are not scientific differences.", "",
              f"Final regression: {checks['full_backend']['tests']} tests, {checks['full_backend']['failures']} failures, {checks['full_backend']['errors']} errors, {checks['full_backend']['skipped']} skipped. Ruff/compileall/git diff checks: {checks['status']}. Detailed logs and warning text are preserved. No existing test was weakened.", "",
              "## Frozen identities and reproducibility", ""]
    for key in ("candidate_configuration_sha256", "xqrs_sha256", "evaluator_sha256", "package_identity"):
        lines.append(f"- {key}: `{package[key]}`")
    lines += [f"- Validation session: `{decision['session']['identity_sha256']}`", f"- Protocol: `{decision['session']['protocol_sha256']}`", f"- Descriptor: `{decision['session']['descriptor_sha256']}`", f"- Manifest: `{decision['session']['manifest_sha256']}`", "",
              "Session and bootstrap reproducibility were checked from persisted evidence without detector reruns. Per-record completion hashes, source hashes, environment and artifact hashes are preserved. The INCART qualification session is distinct from this SVDB validation session.", "",
              "## Interpretation limits and stop state", "", decision["lineage_limitation"], "",
              "This is detector validation only. It establishes neither diagnostic/disease-classification validation, clinical safety, anatomical R accuracy, nor production readiness. No additional validation dataset was used or selected. Production and Priority #3 were not changed or started.", "",
              "Final state: `" + decision["next_state"] + "`. Stop."]
    with (BASE / "phase4b-report.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
