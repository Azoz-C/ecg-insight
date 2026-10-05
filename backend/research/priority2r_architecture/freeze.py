"""Start integrity freeze and outcome-blind architecture/protocol seal."""

import inspect
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from wfdb import processing

from research.priority2r_phase3.common import ROOT, digest, read, save

DOCS = ROOT / "docs/priority2r/architecture-cycle"
START = DOCS / "start"
OUT = ROOT / "backend/research/results/priority2r/architecture-cycle"
C2 = ROOT / "docs/priority2r/cycle2"
P3 = ROOT / "docs/priority2r/phase3"
P2_PROTOCOL = P3 / "phase3-lock-protocol.json"
P2R_CANDIDATES = ROOT / "backend/research/priority2r/candidates.py"
P2R_TRACE = ROOT / "backend/research/priority2r/trace.py"


def inventory_exact(docs, out, inventory_name, excluded):
    rows = read(docs / inventory_name)
    expected = {row["path"]: row["sha256"] for row in rows}
    actual = {
        path.relative_to(ROOT).as_posix(): digest(path)
        for folder in (docs, out)
        for path in folder.rglob("*")
        if path.is_file() and path.name not in excluded
    }
    if expected != actual:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        changed = sorted(k for k in set(expected) & set(actual) if expected[k] != actual[k])
        raise AssertionError({"missing": missing[:10], "extra": extra[:10], "changed": changed[:10]})
    return len(expected)


def verify_old_evidence():
    cycle2_verification = read(C2 / "cycle2-verification.json")
    assert cycle2_verification["status"] == "passed"
    assert cycle2_verification["artifact_count"] == 69
    assert digest(C2 / "cycle2-artifact-inventory.json") == cycle2_verification[
        "artifact_inventory_sha256"
    ]
    cycle2_count = inventory_exact(
        C2,
        ROOT / "backend/research/results/priority2r/cycle2",
        "cycle2-artifact-inventory.json",
        {"cycle2-artifact-inventory.json", "cycle2-verification.json"},
    )
    assert cycle2_count == 69

    phase3_verification = read(P3 / "phase3-verification.json")
    assert phase3_verification["status"] == "passed"
    assert phase3_verification["artifact_count"] == 780
    assert phase3_verification["decision"] == "LOCK NEITHER — RETURN TO REMEDIATION DEVELOPMENT"
    assert digest(P3 / "phase3-report.md") == "ebca93c4d98ad69a246ca69274910b33218af7b26a276d7495c435d74d1bfb0e"
    assert digest(P3 / "artifact-inventory.json") == "dbcb97bd2e799c4ec96dc1887a1f2ed0ac8e5e3c0281188f15fd0ec298577aa5"
    phase3_count = inventory_exact(
        P3,
        ROOT / "backend/research/results/priority2r/phase3",
        "artifact-inventory.json",
        {"artifact-inventory.json", "phase3-verification.json"},
    )
    assert phase3_count == 780

    manifest_path = ROOT / "backend/research/results/priority2r/cycle2/input-hashes.json"
    input_hashes = read(manifest_path)
    assert len(input_hashes) == 25529

    def check(item):
        name, checksum = item
        path = ROOT / name
        return name if not path.is_file() or digest(path) != checksum else None

    with ThreadPoolExecutor(max_workers=8) as pool:
        mismatches = [name for name in pool.map(check, input_hashes.items()) if name]
    if mismatches:
        raise AssertionError(f"Frozen pre-cycle inputs drifted: {mismatches[:20]}")

    p2 = ROOT / "docs/priority2"
    p1 = ROOT / "docs/priority2r/phase1"
    p2r2 = ROOT / "docs/priority2r/phase2"
    p2_decision = read(p2 / "decision.json")
    p1_verification = read(p1 / "phase1-verification.json")
    p2r2_verification = read(p2r2 / "phase2-verification.json")
    protocol = read(P2_PROTOCOL)
    assert p2_decision["decision"] == "REMEDIATION REQUIRED"
    assert p1_verification["status"] == "passed" and p1_verification["phase1_complete"]
    assert p2r2_verification["status"] == "passed" and p2r2_verification["phase2_complete"]
    assert read(P3 / "phase3-decision.json")["phase4_performed"] is False
    assert read(C2 / "cycle2-candidate-registry.json")["candidate_count"] == 0
    prior_tests = read(C2 / "cycle2-regression-gates.json")
    assert prior_tests["full_backend"]["passed"] == 441
    assert prior_tests["frozen_evaluator"]["passed"] == 38
    assert prior_tests["priority2r_regression"]["passed"] == 83
    assert prior_tests["cycle2"]["passed"] == 17

    return {
        "cycle2_artifacts": cycle2_count,
        "phase3_artifacts": phase3_count,
        "frozen_input_files": len(input_hashes),
        "frozen_input_manifest": manifest_path.relative_to(ROOT).as_posix(),
        "frozen_input_manifest_sha256": digest(manifest_path),
        "priority2": {"decision": p2_decision["decision"], "artifact_inventory_sha256": digest(p2 / "artifact-inventory.json")},
        "phase1": {"status": p1_verification["status"], "verification_sha256": digest(p1 / "phase1-verification.json")},
        "phase2": {"status": p2r2_verification["status"], "verification_sha256": digest(p2r2 / "phase2-verification.json")},
        "phase3": {
            "decision": read(P3 / "phase3-decision.json")["decision"],
            "report_sha256": digest(P3 / "phase3-report.md"),
            "inventory_sha256": digest(P3 / "artifact-inventory.json"),
        },
        "cycle2": {
            "classification": cycle2_verification["classification"],
            "report_sha256": digest(C2 / "cycle2-report.md"),
            "inventory_sha256": digest(C2 / "cycle2-artifact-inventory.json"),
        },
        "evaluator_sha256": protocol["evaluator_sha256"],
        "c01_c02_source_sha256": protocol["candidate_source_sha256"],
        "c01_c02_config_sha256": protocol["candidate_config_sha256"],
        "dataset_manifest_sha256": digest(p2 / "dataset-manifest.json"),
        "quality_model_sha256": {
            item["path"]: item["sha256"] for item in read(C2 / "cycle2-artifact-inventory.json")
            if item["path"].startswith("backend/research/models/")
        },
        "prior_regression_counts": prior_tests,
        "mismatches": [],
    }


def start():
    prior_manifest = ROOT / "backend/research/results/priority2r/cycle2/input-hashes.json"
    existing = read(prior_manifest) if prior_manifest.exists() else None
    assert existing is not None
    checks = verify_old_evidence()
    packages = {
        name: version(name)
        for name in ("numpy", "scipy", "wfdb", "pandas", "pytest", "ruff", "matplotlib", "pydantic")
    }
    data = {
        "status": "passed",
        "started_utc": datetime.now(UTC).isoformat(),
        "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "worktree_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "packages": packages,
        },
        "verified_prior_evidence": checks,
        "cycle2_start_freeze_sha256": digest(C2 / "cycle2-start-freeze.json"),
        "source_hashes": {
            "backend/app/processing/peaks.py": digest(ROOT / "backend/app/processing/peaks.py"),
            "backend/app/processing/filters.py": digest(ROOT / "backend/app/processing/filters.py"),
            "backend/app/processing/qualified.py": digest(ROOT / "backend/app/processing/qualified.py"),
            "backend/app/processing/validity.py": digest(ROOT / "backend/app/processing/validity.py"),
            "backend/research/priority2/evaluation.py": digest(ROOT / "backend/research/priority2/evaluation.py"),
            "backend/research/priority2r/trace.py": digest(P2R_TRACE),
            "backend/research/priority2r/candidates.py": digest(P2R_CANDIDATES),
        },
        "input_hash_manifest": "backend/research/results/priority2r/cycle2/input-hashes.json",
        "input_hash_manifest_sha256": digest(prior_manifest),
        "data_role": "MIT-BIH, NSTDB, all gap descendants, short-span/context cases, and deterministic engineering signals are exposed development; independent validation is quarantined.",
        "scope": "Research-only architecture benchmark; no candidate lock, independent validation, production change or Priority #3.",
    }
    save(START / "architecture-cycle-start.json", data)
    print(f"Architecture start freeze passed: {checks['frozen_input_files']} protected inputs", flush=True)


def audit_and_seal():
    start_record = read(START / "architecture-cycle-start.json")
    assert start_record["status"] == "passed"
    qrs_source = Path(inspect.getsourcefile(processing.XQRS)).resolve()
    assert qrs_source == Path(inspect.getsourcefile(processing.gqrs_detect)).resolve()
    license_path = ROOT / "backend/.venv/Lib/site-packages/wfdb-4.3.1.dist-info/licenses/LICENSE"
    license_sha = digest(license_path)
    source_sha = digest(qrs_source)
    source_size = qrs_source.stat().st_size
    xqrs_conf = processing.XQRS.Conf()
    xqrs_defaults = {
        name: getattr(xqrs_conf, name)
        for name in ("hr_init", "hr_max", "hr_min", "qrs_width", "qrs_thr_init", "qrs_thr_min", "ref_period", "t_inspect_period")
    }
    gqrs_signature = str(inspect.signature(processing.gqrs_detect))
    audit = {
        "status": "passed",
        "wfdb_version": version("wfdb"),
        "package_license": "MIT License",
        "package_license_sha256": license_sha,
        "implementation_language": "Python",
        "implementation_module": qrs_source.relative_to(ROOT).as_posix(),
        "implementation_bytes": source_size,
        "implementation_sha256": source_sha,
        "reference_release": "MIT-LCP/wfdb-python v4.3.1 (tag commit 7c9cd42); evaluation executes locally installed source only",
        "official_release_url": "https://github.com/MIT-LCP/wfdb-python/releases/tag/v4.3.1",
        "official_source_url": "https://github.com/MIT-LCP/wfdb-python/blob/v4.3.1/wfdb/processing/qrs.py",
        "official_docs_url": "https://wfdb.readthedocs.io/en/4.3.1/processing.html",
        "xqrs": {
            "class": "wfdb.processing.XQRS",
            "signature": str(inspect.signature(processing.XQRS)),
            "conf_signature": str(inspect.signature(processing.XQRS.Conf)),
            "default_conf": xqrs_defaults,
            "native_input": "one-dimensional calibrated physical ECG in mV and fs; no application display filter applied",
            "preprocessing": "order-2 Butterworth 5–20 Hz bandpass, forward-backward; Ricker/Mexican-hat MWI with width qrs_width; square; local maxima",
            "adaptive_logic": "optional default learn=True scans 8 calibration beats using filtered-waveform/Ricker correlation >0.6; fallback to default initialization if learning fails; adaptive QRS/noise amplitudes and RR; threshold 0.25*QRS + 0.75*noise; refractory; optional T-wave test is disabled by default; RR-based 1.66 backsearch at half threshold",
            "output_fiducial": "local maximum of squared integrated Ricker response; detector-native QRS fiducial, not a validated anatomical R landmark",
            "state_reset": "new XQRS instance per observed span; no cross-gap state carry",
            "instrumentation": "Research subclass observes calls and threshold state; installed source is not patched",
        },
        "gqrs": {
            "function": "wfdb.processing.gqrs_detect",
            "signature": gqrs_signature,
            "native_input": "one-dimensional calibrated physical ECG in mV via sig=, fs; this path auto-converts to 24-bit digital with derived gain/zero; do not supply MIT-BIH ADC metadata",
            "documented_digital_input": "d_sig requires actual adc_gain and adc_zero; not used in the native physical-input benchmark",
            "default_parameters": {"threshold": 1.0, "hr": 75, "RRdelta": 0.2, "RRmin": 0.28, "RRmax": 2.4, "QS": 0.07, "QT": 0.35, "RTmin": 0.25, "RTmax": 0.33, "QRSa": 750, "QRSamin": 130},
            "preprocessing": "trapezoid low-pass filter, QRS matched-filter convolution, learned adaptive interval/peak/QRS thresholds, refractory/RR checks, primary/secondary peak and T-wave behavior, backsearch",
            "adaptive_logic": "new function invocation and new GQRS object for every independent span; no cross-gap state carry",
            "reference_fiducial": "sample coordinate of returned GQRS annotation, treated as detected QRS fiducial; no anatomical landmark claim",
            "source_status": "local 4.3.1 docstring states this direct WFDB port is not being developed/supported and documents known issues; retained as a comparator",
        },
        "pan_tompkins_or_hamilton": {
            "status": "NOT ELIGIBLE — IMPLEMENTATION PROVENANCE INSUFFICIENT",
            "reason": "No third exact, version-pinned, licensed reference implementation has been established from the installed environment and sealed source audit. No third architecture will be substituted after scoring.",
        },
    }
    save(DOCS / "architecture-source-audit.json", audit)
    eligibility = {
        "status": "sealed_before_scoring",
        "architectures": [
            {"id": "frozen_current", "benchmark_eligible": True, "role": "frozen comparator", "source_sha256": start_record["source_hashes"]["backend/app/processing/peaks.py"]},
            {"id": "wfdb_xqrs_4_3_1_default", "benchmark_eligible": True, "potential_candidate": True, "input_contract": "known calibrated physical values converted to mV; structured unsupported status for unknown/unscaled values", "source_sha256": source_sha},
            {"id": "wfdb_gqrs_4_3_1_default", "benchmark_eligible": True, "potential_candidate": True, "input_contract": "physical mV sig= path, 24-bit auto-ADC inside WFDB; generic digital input without real gain/zero is ineligible", "source_sha256": source_sha},
            {"id": "architecture_c", "benchmark_eligible": False, "status": audit["pan_tompkins_or_hamilton"]["status"], "reason": audit["pan_tompkins_or_hamilton"]["reason"]},
        ],
        "sealed_before_results": True,
        "no_replacement_after_outcomes": True,
    }
    save(DOCS / "architecture-eligibility.json", eligibility)
    protocol = {
        "status": "sealed_before_scoring",
        "architectures": ["frozen_current", "wfdb_xqrs_4_3_1_default", "wfdb_gqrs_4_3_1_default"],
        "source_audit_sha256": digest(DOCS / "architecture-source-audit.json"),
        "eligibility_sha256": digest(DOCS / "architecture-eligibility.json"),
        "source_sha256": {
            "wfdb_processing_qrs_py": source_sha,
            "wfdb_license": license_sha,
            **start_record["source_hashes"],
        },
        "xqrs_default_conf": xqrs_defaults,
        "xqrs_detect": {"learn": True, "verbose": False},
        "gqrs_detect": {"sig": "physical_mV", "fs": "record fs", "all other args": "WFDB 4.3.1 defaults"},
        "native_signal": "frozen MIT-BIH p_signal calibrated physical mV at original 360 Hz; no application display filter or resampling",
        "full_record_cases": "all 48 MIT-BIH records × both channels (same exposed inventory)",
        "gap_cases": "all rows in frozen docs/priority2/gap-manifest.json; derive each observed span by removing only declared missing intervals; fresh state per span",
        "boundary_cases": "fixed Cycle 2 200 case/reference pairs with distance <250 ms, joined to paired 592-case outputs by case_id/reference_index",
        "context_design": "all frozen 330 strata × 36 ordered pre/post context pairs; exact Cycle 2 sample selection and lengths, same-side samples only",
        "short_spans": "same predeclared context surface and frozen observed-span/filter-availability records; no cutoff inference",
        "nstdb": "existing frozen 118/119 derivatives at +24,+18,+12,+6,0,-6 dB, both channels, existing initial_clean/interleaved_clean/noisy interval schedule",
        "comparator": "frozen Priority #2 evaluator source and inclusive 150 ms one-to-one matching, unchanged",
        "localization_adapter": {
            "applies_after_native_detection": True,
            "source": "frozen backend/app/processing/peaks.py operation only",
            "input": "same-span default display-filtered physical mV signal",
            "radius": "round(0.10*fs) samples each side",
            "baseline": "median in [candidate-round(0.30*fs), candidate+round(0.30*fs)) clipped to the same span",
            "choice": "argmax(abs(display_filtered[search]-baseline)); first maximum on ties",
            "other_logic_applied": False,
            "output_name": "localized beat extremum; not validated anatomical R landmark",
        },
        "prohibited": ["parameter tuning", "ensembles", "annotation/record-conditioned inference", "resampling", "cross-gap samples/state/RR", "new annotated data", "candidate lock", "Phase 4", "production changes"],
        "candidate_limit": 3,
        "candidate_ids_if_justified": ["R2R-C03", "R2R-C04", "R2R-C05"],
        "candidate_ids_registered_before_results": [],
    }
    save(DOCS / "architecture-study-protocol.json", protocol)
    seal = {
        "status": "passed",
        "sealed_utc": datetime.now(UTC).isoformat(),
        "sealed_before_scoring": True,
        "eligibility_sha256": digest(DOCS / "architecture-eligibility.json"),
        "protocol_sha256": digest(DOCS / "architecture-study-protocol.json"),
        "source_audit_sha256": digest(DOCS / "architecture-source-audit.json"),
        "architecture_set": protocol["architectures"],
    }
    save(DOCS / "architecture-study-seal.json", seal)
    print("Architecture provenance, eligibility, and protocol sealed before scoring", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("start", "seal"))
    {"start": start, "seal": audit_and_seal}[parser.parse_args().stage]()
