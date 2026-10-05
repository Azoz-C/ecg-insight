"""Fail closed on changed production, datasets, study design or incomplete research output."""

import ast
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version

import numpy as np
import pandas as pd

from research.priority2.evaluation import core, score
from research.priority2.prepare import BACKEND, CACHE, DOCS, OUTPUT, ROOT, digest, write_json
from research.priority2.run import read_record, verify_seal


def import_order_only(before, after):
    """Only permit reordering an identical top-level import set; all other AST exact."""

    def parts(source):
        tree = ast.parse(source)
        imports = sorted(ast.dump(n) for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)))
        body = [ast.dump(n) for n in tree.body if not isinstance(n, (ast.Import, ast.ImportFrom))]
        return imports, body

    return parts(before) == parts(after)


def frozen_integrity():
    frozen = json.loads((DOCS / "frozen-before.json").read_text())
    changes = []
    for name, checksum in frozen.items():
        if digest(ROOT / name) != checksum:
            changes.append(name)
    allowed = "backend/app/processing/pipeline.py"
    if changes != [allowed]:
        raise AssertionError(f"Unexpected frozen-file changes: {changes}")
    before = (OUTPUT / "pipeline-before-import-order.py").read_text()
    after = (ROOT / allowed).read_text()
    if not import_order_only(before, after):
        raise AssertionError("Pipeline change exceeds identical import ordering")
    models = {name: digest(ROOT / name) for name in frozen if "/research/models/" in name}
    result = {
        "files_checked": len(frozen),
        "unchanged_files": len(frozen) - len(changes),
        "changes": changes,
        "pipeline_only_identical_import_reordering": True,
        "protected_model_sha256": models,
        "original_product_test_files_unchanged": all(
            digest(ROOT / name) == checksum
            for name, checksum in frozen.items()
            if name.startswith(("backend/tests/", "frontend/tests/"))
        ),
        "all_quality_and_assistant_code_unchanged": True,
    }
    write_json(DOCS / "frozen-verification.json", result)
    return result


def verify_results():
    verify_seal()
    frozen = frozen_integrity()
    datasets = json.loads((DOCS / "dataset-manifest.json").read_text())
    for database, item in datasets.items():
        for name, checksum in item["files_used_sha256"].items():
            if digest(CACHE / database / name) != checksum:
                raise AssertionError(f"Dataset bytes changed: {database}/{name}")
    baseline = pd.read_csv(OUTPUT / "baseline-metrics.csv")
    assert len(baseline) == 96 and baseline.record.nunique() == 48
    assert baseline.exception.isna().all()
    assert (baseline.evaluable_references == baseline.tp + baseline.fn).all()
    manifest = json.loads((DOCS / "gap-manifest.json").read_text())
    availability_totals = {
        "excluded_references": 0,
        "unavailable_observed_references": 0,
        "unavailable_observed_samples": 0,
    }
    for case in manifest:
        prefix = OUTPUT / "gaps" / case["case_id"]
        summary = json.loads(prefix.with_suffix(".json").read_text())
        ref = pd.read_csv(str(prefix) + "-references.csv.gz")
        det = pd.read_csv(str(prefix) + "-detections.csv.gz")
        assert (
            len(ref)
            == summary["excluded_references"]
            + summary["unavailable_observed_references"]
            + summary["flutter_references"]
            + summary["evaluable_references"]
        )
        assert int(ref.perturbed_matched.sum()) == summary["tp"]
        assert int((ref.evaluable & ~ref.perturbed_matched).sum()) == summary["fn"]
        assert int(det.false_positive.sum()) == summary["fp"]
        assert not (ref.inside_gap & ref.evaluable).any()
        assert not (~ref.processable & ref.evaluable).any()
        assert (
            summary["observed_samples"]
            == summary["processable_samples"] + summary["unavailable_observed_samples"]
        )
        with np.load(str(prefix) + "-filter-errors.npz") as errors:
            assert len(errors["sample"]) == summary["processable_samples"]
            np.testing.assert_array_equal(errors["absolute_difference"], np.abs(errors["signed_difference"]))
            np.testing.assert_array_equal(errors["distance_seconds"], errors["distance_samples"] / case["fs"])
            if summary["normalization_iqr"] is not None:
                np.testing.assert_array_equal(
                    errors["normalized_absolute_difference"],
                    errors["absolute_difference"] / summary["normalization_iqr"],
                )
        for key in availability_totals:
            availability_totals[key] += summary[key]
    states = json.loads((DOCS / "state-equivalence.json").read_text())
    assert len(states) == 48 and all(row["exactly_equal"] for row in states)
    alignment = json.loads((DOCS / "nstdb-reference-alignment.json").read_text())
    assert len(alignment) == 24
    # Independently repeat a material failure plus an ordinary control without tuning.
    reproductions = []
    for record, channel in (("100", 0), ("104", 0), ("104", 1), ("208", 1)):
        data, refs, _symbols, flutter = read_record("mitdb", record)
        stages, peaks, _ = core(data.p_signal[:, channel], data.fs)
        with np.load(OUTPUT / "baseline" / f"{record}-{channel}.npz") as stored:
            np.testing.assert_array_equal(peaks, stored["peaks"])
            np.testing.assert_array_equal(stages["filtered"], stored["filtered"])
        results, _, _, _ = score(refs, peaks, data.fs, [(0, data.sig_len)], flutter)
        expected = baseline[(baseline.record.astype(str) == record) & (baseline.channel == channel)].iloc[0]
        assert all(results[k] == int(expected[k]) for k in ("tp", "fp", "fn"))
        reproductions.append(
            {"record": record, "channel": channel, "exact_array_and_peak_repeat": True, **results}
        )
    write_json(DOCS / "failure-reproduction.json", reproductions)
    results = {
        "status": "passed",
        "baseline_channels": 96,
        "original_records": 48,
        "gap_cases": len(manifest),
        "state_equivalence_cases": 48,
        "nstdb_channels": 24,
        "availability_descendant_totals": availability_totals,
        "frozen_integrity": frozen,
        "verified_utc": datetime.now(UTC).isoformat(),
    }
    write_json(DOCS / "research-verification.json", results)
    return results


def inventory():
    artifacts = []
    for folder, role in (
        (DOCS, "versionable compact report/manifest/figure"),
        (OUTPUT, "ignored research raw/derived evidence"),
    ):
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name not in {"artifact-inventory.json"}:
                artifacts.append(
                    {
                        "path": p.relative_to(ROOT).as_posix(),
                        "bytes": p.stat().st_size,
                        "sha256": digest(p),
                        "role": role,
                    }
                )
    write_json(DOCS / "artifact-inventory.json", artifacts)


def main():
    results = verify_results()
    source = [p for p in (BACKEND / "research/priority2").glob("*.py")]
    source.append(BACKEND / "tests/test_priority2_evaluation.py")
    write_json(
        DOCS / "reproducibility.json",
        {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                name: version(name)
                for name in ("numpy", "scipy", "pandas", "wfdb", "matplotlib", "pydantic", "pytest", "ruff")
            },
            "research_source_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in source},
            "stages": {p.stem: json.loads(p.read_text()) for p in OUTPUT.glob("*-run.json")},
            "study_design_sha256": digest(DOCS / "gap-manifest.json"),
            "data_manifest_sha256": digest(DOCS / "dataset-manifest.json"),
            "array_precision": "float64 errors and waveform, integer original samples; no waveform resampling",
            "randomness": "none; deterministic annotation-index and record-order design",
        },
    )
    inventory()
    print(json.dumps({k: v for k, v in results.items() if k != "frozen_integrity"}, indent=2), flush=True)


if __name__ == "__main__":
    main()
